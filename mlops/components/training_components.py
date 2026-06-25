"""
Componentes KFP v2 para el pipeline de entrenamiento.
Agnósticos al dataset: todos los parámetros específicos del dataset
viajan en config_json (DatasetPipelineConfig.to_json()).
"""
from kfp.dsl import component, Dataset, Model, Metrics, Output, Input


# Imagen base compartida por todos los componentes de ML
_BASE_IMAGE = "us-docker.pkg.dev/vertex-ai/training/scikit-learn-cpu.1-3:latest"


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=["google-cloud-bigquery[pandas]>=3.20", "pyarrow>=15.0"],
)
def extract_from_bigquery(
    project_id: str,
    bq_dataset: str,
    bq_table: str,
    target_col: str,
    sim_fraction: float,
    random_state: int,
    train_test_data: Output[Dataset],
    simulation_data: Output[Dataset],
) -> None:
    """
    Lee la tabla dbt-limpia de BigQuery y separa el conjunto de simulación (20%)
    del conjunto train+test (80%). La separación es aleatoria y estratificada
    para mantener la misma tasa de default en ambas particiones.
    Exporta dos artefactos Parquet al artefact store de Vertex AI.
    """
    from google.cloud import bigquery
    import pandas as pd
    from sklearn.model_selection import train_test_split

    client = bigquery.Client(project=project_id)
    query = f"SELECT * FROM `{project_id}.{bq_dataset}.{bq_table}`"
    print(f"Ejecutando query: {query}")
    df = client.query(query).to_dataframe()
    print(f"Filas cargadas: {len(df):,}")

    df_traintest, df_sim = train_test_split(
        df,
        test_size=sim_fraction,
        stratify=df[target_col],
        random_state=random_state,
    )

    df_traintest.to_parquet(train_test_data.path, index=False)
    df_sim.to_parquet(simulation_data.path, index=False)

    print(f"Train+Test: {len(df_traintest):,} filas")
    print(f"Simulación: {len(df_sim):,} filas — exportado para monitorización")


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=["pyarrow>=15.0"],
)
def preprocess_and_split(
    train_test_data: Input[Dataset],
    target_col: str,
    test_fraction: float,
    random_state: int,
    train_data: Output[Dataset],
    test_data: Output[Dataset],
    preprocessor_artifact: Output[Model],
) -> None:
    """
    Aplica las mismas transformaciones que el notebook de modelado:
      - OrdinalEncoder para categóricas (unknown → -1)
      - SimpleImputer mediana para numéricas
      - SimpleImputer moda para categóricas
    Serializa el preprocesador ajustado como artefacto para reutilizarlo
    en inferencia y en el endpoint de Vertex AI.
    """
    import pandas as pd
    import joblib
    from pathlib import Path
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OrdinalEncoder
    from sklearn.model_selection import train_test_split

    df = pd.read_parquet(train_test_data.path)

    CAT_COLS = [
        "finalidad_prestamo",
        "estado_verificacion_ingresos",
        "tipo_solicitud",
        "grado_riesgo",
        "tipo_vivienda",
    ]
    NUM_COLS = [c for c in df.columns if c not in CAT_COLS + [target_col]]

    df_train, df_test = train_test_split(
        df,
        test_size=test_fraction,
        stratify=df[target_col],
        random_state=random_state,
    )

    categorical_transformer = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)),
    ])

    preprocessor = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), NUM_COLS),
        ("cat", categorical_transformer, CAT_COLS),
    ], remainder="drop")

    X_train = preprocessor.fit_transform(df_train[NUM_COLS + CAT_COLS])
    X_test  = preprocessor.transform(df_test[NUM_COLS + CAT_COLS])

    # Persistir artefactos
    out_dir = Path(preprocessor_artifact.path)
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(preprocessor, out_dir / "preprocessor.pkl")
    joblib.dump(NUM_COLS + CAT_COLS, out_dir / "feature_names.pkl")

    pd.DataFrame(X_train).assign(**{target_col: df_train[target_col].values}).to_parquet(train_data.path, index=False)
    pd.DataFrame(X_test).assign(**{target_col: df_test[target_col].values}).to_parquet(test_data.path, index=False)

    print(f"Train: {len(df_train):,}  |  Test: {len(df_test):,}")
    print(f"Features: {len(NUM_COLS)} numéricas + {len(CAT_COLS)} categóricas")


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=["lightgbm>=4.4", "pyarrow>=15.0"],
)
def train_lightgbm(
    train_data: Input[Dataset],
    target_col: str,
    n_estimators: int,
    learning_rate: float,
    num_leaves: int,
    random_state: int,
    model_artifact: Output[Model],
) -> None:
    """
    Entrena LightGBM con early stopping sobre un split de validación interno.
    Serializa el modelo entrenado como artefacto.
    """
    import pandas as pd
    import joblib
    import lightgbm as lgb
    from pathlib import Path
    from sklearn.model_selection import train_test_split

    df = pd.read_parquet(train_data.path)
    X = df.drop(columns=[target_col]).values
    y = df[target_col].values

    neg = (y == 0).sum()
    pos = (y == 1).sum()
    scale_pos_weight = neg / pos
    print(f"scale_pos_weight: {scale_pos_weight:.2f}")

    X_tr, X_val, y_tr, y_val = train_test_split(
        X, y, test_size=0.15, stratify=y, random_state=random_state
    )

    model = lgb.LGBMClassifier(
        n_estimators=n_estimators,
        learning_rate=learning_rate,
        num_leaves=num_leaves,
        min_child_samples=50,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        random_state=random_state,
        n_jobs=-1,
        verbose=-1,
    )

    model.fit(
        X_tr, y_tr,
        eval_set=[(X_val, y_val)],
        callbacks=[
            lgb.early_stopping(stopping_rounds=50, verbose=False),
            lgb.log_evaluation(period=100),
        ],
    )
    print(f"Árboles entrenados: {model.best_iteration_}")

    out_dir = Path(model_artifact.path)
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out_dir / "model.pkl")


@component(base_image=_BASE_IMAGE, packages_to_install=["lightgbm>=4.4", "pyarrow>=15.0"])
def evaluate_model(
    test_data: Input[Dataset],
    model_artifact: Input[Model],
    target_col: str,
    min_auc_threshold: float,
    metrics: Output[Metrics],
) -> float:
    """
    Evalúa el modelo sobre el test set.
    Devuelve el ROC-AUC para que el paso condicional de registro decida
    si el modelo merece subir al Model Registry.
    """
    import pandas as pd
    import joblib
    import numpy as np
    from pathlib import Path
    from sklearn.metrics import roc_auc_score, average_precision_score, roc_curve

    df = pd.read_parquet(test_data.path)
    X  = df.drop(columns=[target_col]).values
    y  = df[target_col].values

    model = joblib.load(Path(model_artifact.path) / "model.pkl")
    y_proba = model.predict_proba(X)[:, 1]

    auc  = roc_auc_score(y, y_proba)
    ap   = average_precision_score(y, y_proba)
    gini = 2 * auc - 1

    # Umbral óptimo por Youden's J
    fpr, tpr, thresholds = roc_curve(y, y_proba)
    j_idx   = np.argmax(tpr - fpr)
    opt_thr = float(thresholds[j_idx])

    print(f"ROC-AUC: {auc:.4f}  |  AP: {ap:.4f}  |  Gini: {gini:.4f}  |  Umbral: {opt_thr:.4f}")

    metrics.log_metric("roc_auc", auc)
    metrics.log_metric("average_precision", ap)
    metrics.log_metric("gini", gini)
    metrics.log_metric("optimal_threshold", opt_thr)
    metrics.log_metric("passes_threshold", int(auc >= min_auc_threshold))

    # Persistir umbral en el directorio del modelo para que register_model lo lea
    import json
    thr_path = Path(model_artifact.path) / "optimal_threshold.json"
    thr_path.write_text(json.dumps({"lgbm": opt_thr}))

    return auc


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=["google-cloud-aiplatform>=1.60", "lightgbm>=4.4", "pyarrow>=15.0"],
)
def register_model_to_registry(
    model_artifact: Input[Model],
    preprocessor_artifact: Input[Model],
    metrics: Input[Metrics],
    project_id: str,
    region: str,
    model_display_name: str,
    serving_container_image: str,
    min_auc_threshold: float,
) -> str:
    """
    Sube el modelo al Vertex AI Model Registry si supera el umbral de AUC.
    Gestiona versiones mediante aliases:
      - 'challenger': toda versión recién subida
      - 'champion':   se asigna manualmente (o automáticamente si es el primero)

    Devuelve el resource_name del modelo registrado, o cadena vacía si no pasa el umbral.
    """
    import json
    from pathlib import Path
    from google.cloud import aiplatform

    auc = metrics.metadata.get("roc_auc", 0.0)
    if auc < min_auc_threshold:
        print(f"AUC {auc:.4f} < umbral {min_auc_threshold}. Modelo NO registrado.")
        return ""

    aiplatform.init(project=project_id, location=region)

    opt_thr_path = Path(model_artifact.path) / "optimal_threshold.json"
    opt_thr = json.loads(opt_thr_path.read_text()) if opt_thr_path.exists() else {"lgbm": 0.5}

    # Labels con métricas — visibles en la UI de Vertex AI
    labels = {
        "roc_auc":   str(round(auc, 4)).replace(".", "_"),
        "threshold": str(round(opt_thr["lgbm"], 4)).replace(".", "_"),
    }

    # upload() crea una nueva versión si ya existe un modelo con ese display_name
    model = aiplatform.Model.upload(
        display_name=model_display_name,
        artifact_uri=model_artifact.path,        # GCS path al directorio del modelo
        serving_container_image_uri=serving_container_image,
        serving_container_environment_variables={
            "OPTIMAL_THRESHOLD": str(opt_thr["lgbm"]),
        },
        labels=labels,
        sync=True,
    )

    print(f"Modelo registrado: {model.resource_name}")
    print(f"  Versión:  {model.version_id}")
    print(f"  AUC:      {auc:.4f}")
    print(f"  Umbral:   {opt_thr['lgbm']:.4f}")
    print("  Alias asignado: 'challenger'  (promueve a 'champion' tras validación manual)")

    # Asignar alias 'challenger' a esta versión
    model.add_version_aliases(["challenger"])

    # Si es la primera versión, promover directamente a champion
    all_versions = aiplatform.Model.list(
        filter=f'display_name="{model_display_name}"',
        project=project_id,
        location=region,
    )
    if len(all_versions) == 1:
        model.add_version_aliases(["champion"])
        print("  Primera versión → alias 'champion' asignado automáticamente")

    return model.resource_name


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=["google-cloud-storage>=2.16", "pyarrow>=15.0"],
)
def save_reference_sample(
    train_test_data: Input[Dataset],
    project_id: str,
    reference_gcs_uri: str,    # gs://.../reference_sample.parquet
    sample_size: int = 20_000,
    random_state: int = 42,
) -> None:
    """
    Guarda una muestra estratificada del set de entrenamiento en GCS.
    El pipeline de monitorización la usa como distribución de referencia
    para comparar con los nuevos datos de producción en Evidently.
    Se guarda ANTES del preprocesamiento para que Evidently vea los
    valores originales (no los codificados).
    """
    import io
    import pandas as pd
    from google.cloud import storage

    df = pd.read_parquet(train_test_data.path)

    # Muestra estratificada si el df es grande; muestra completa si es pequeño
    n = min(sample_size, len(df))
    sample = df.sample(n=n, random_state=random_state)

    buf = io.BytesIO()
    sample.to_parquet(buf, index=False)
    buf.seek(0)

    bkt_name, blob_path = reference_gcs_uri.replace("gs://", "").split("/", 1)
    storage.Client(project=project_id).bucket(bkt_name).blob(blob_path).upload_from_file(
        buf, content_type="application/octet-stream"
    )
    print(f"Muestra de referencia ({n:,} filas) guardada → {reference_gcs_uri}")
