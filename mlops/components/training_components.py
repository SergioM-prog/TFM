"""
Componentes KFP v2 para el pipeline de entrenamiento.
Agnósticos al dataset: todos los parámetros específicos del dataset
viajan en config_json (DatasetPipelineConfig.to_json()).
"""
from kfp.dsl import component, Dataset, Model, Metrics, Output, Input


# Imagen base compartida por todos los componentes de ML.
# Antes se usaba la imagen prebuilt de Vertex (scikit-learn-cpu.1-3), retirada por Google.
# Usamos una imagen Python pública estable (la variante full incluye libgomp1 para LightGBM)
# y declaramos el stack científico explícitamente en cada componente.
_BASE_IMAGE = "python:3.10"

# Stack científico que antes proveía la imagen base prebuilt.
# scikit-learn se fija a 1.3.x para que los pickles del preprocessor (ColumnTransformer)
# sean compatibles con el serving container de predicción prediction/sklearn-cpu.1-3.
_SCI_STACK = [
    "scikit-learn~=1.3.2",
    "numpy<2.0",
    "pandas>=2.0,<2.3",
    "joblib>=1.3",
    "pyarrow>=15.0",
]


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_SCI_STACK + [
        "google-cloud-bigquery[pandas]>=3.20",
        "google-cloud-storage>=2.16",
    ],
)
def extract_from_bigquery(
    project_id: str,
    bq_dataset: str,
    bq_table: str,
    target_col: str,
    sim_fraction: float,
    random_state: int,
    train_window_rows: int,
    window_watermark_gcs_uri: str,
    train_test_data: Output[Dataset],
    simulation_data: Output[Dataset],
    train_window_mode: str = "full",
    train_window_fraction: float = 0.0,
) -> int:
    """
    Lee la tabla dbt-limpia de BigQuery y separa el conjunto de simulación (20%)
    del conjunto train+test (80%). La separación es aleatoria y estratificada
    para mantener la misma tasa de default en ambas particiones.
    Exporta dos artefactos Parquet al artefact store de Vertex AI.

    Ventana móvil: si train_window_rows > 0, en lugar de la tabla completa se
    entrena con las `train_window_rows` filas más recientes según el watermark
    de monitorización (filas de producción ya "llegadas"). Al avanzar el
    watermark en X filas, la ventana desliza X: entran X nuevas, salen X viejas.
    Devuelve el offset inicial de la ventana usada (0 si tabla completa).
    """
    import json
    from google.cloud import bigquery, storage
    import pandas as pd
    from sklearn.model_selection import train_test_split

    client = bigquery.Client(project=project_id)
    table_ref = f"`{project_id}.{bq_dataset}.{bq_table}`"

    window_offset = 0
    if train_window_mode == "window" and train_window_rows > 0:
        # Ventana móvil: últimas train_window_rows filas "llegadas" (watermark).
        arrived = 0
        if window_watermark_gcs_uri:
            bkt, path = window_watermark_gcs_uri.replace("gs://", "").split("/", 1)
            blob = storage.Client(project=project_id).bucket(bkt).blob(path)
            if blob.exists():
                arrived = json.loads(blob.download_as_text()).get("offset", 0)
        total = client.get_table(f"{project_id}.{bq_dataset}.{bq_table}").num_rows
        # ventana que termina en la última fila "llegada", sin salirse de la tabla
        window_offset = max(0, min(arrived, total - train_window_rows))
        query = (f"SELECT * FROM {table_ref} "
                 f"LIMIT {train_window_rows} OFFSET {window_offset}")
        print(f"[VENTANA MÓVIL] filas llegadas={arrived:,}, total={total:,} "
              f"→ ventana [{window_offset:,}, {window_offset + train_window_rows:,})")
    elif train_window_mode in ("first_pct", "last_pct") and 0 < train_window_fraction < 1:
        # Selección por porcentaje: primeras/últimas fracción de la tabla (por
        # orden de la tabla; cronológico solo si se ingesta por fecha).
        total = client.get_table(f"{project_id}.{bq_dataset}.{bq_table}").num_rows
        n = max(1, int(total * train_window_fraction))
        window_offset = 0 if train_window_mode == "first_pct" else max(0, total - n)
        query = (f"SELECT * FROM {table_ref} "
                 f"LIMIT {n} OFFSET {window_offset}")
        print(f"[SELECCIÓN {train_window_mode}] total={total:,}, "
              f"fracción={train_window_fraction} → {n:,} filas desde offset {window_offset:,}")
    else:
        query = f"SELECT * FROM {table_ref}"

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
    return window_offset


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_SCI_STACK,
)
def preprocess_and_split(
    train_test_data: Input[Dataset],
    target_col: str,
    cat_cols_json: str,
    test_fraction: float,
    random_state: int,
    feature_engineering: str,
    train_data: Output[Dataset],
    test_data: Output[Dataset],
    preprocessor_artifact: Output[Model],
) -> None:
    """
    Aplica las mismas transformaciones que el notebook de modelado:
      - OrdinalEncoder para categóricas (unknown → -1)
      - SimpleImputer mediana para numéricas
      - SimpleImputer moda para categóricas

    Variantes de feature engineering (parámetro `feature_engineering`):
      - "baseline":   lo anterior tal cual
      - "scaled":     + StandardScaler sobre las numéricas
      - "log_scaled": + arcsinh (log con signo, definido en negativos)
                      y StandardScaler sobre las numéricas

    Serializa el preprocesador ajustado como artefacto para reutilizarlo
    en inferencia y en el endpoint de Vertex AI.
    """
    import json
    import numpy as np
    import pandas as pd
    import joblib
    from pathlib import Path
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OrdinalEncoder, StandardScaler, FunctionTransformer
    from sklearn.model_selection import train_test_split

    df = pd.read_parquet(train_test_data.path)

    # Las categóricas vienen de la config del dataset (cfg.cat_cols), no hardcodeadas.
    # Solo se usan las que existan realmente en la tabla (defensivo frente a esquemas).
    CAT_COLS = [c for c in json.loads(cat_cols_json) if c in df.columns]
    NUM_COLS = [c for c in df.columns if c not in CAT_COLS + [target_col]]

    # Algunos ratios derivados contienen inf (división por cero). El SimpleImputer
    # mediana rechaza inf ("Input X contains infinity"), así que lo convertimos a NaN
    # para que el imputer lo trate como valor faltante. Mismo criterio que el backend.
    df[NUM_COLS] = df[NUM_COLS].replace([np.inf, -np.inf], np.nan)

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

    num_steps = [("imputer", SimpleImputer(strategy="median"))]
    if feature_engineering == "log_scaled":
        # np.arcsinh ≈ log con signo; picklable y definido en toda la recta
        num_steps.append(("log", FunctionTransformer(np.arcsinh)))
    if feature_engineering in ("scaled", "log_scaled"):
        num_steps.append(("scaler", StandardScaler()))
    numeric_transformer = Pipeline(num_steps)
    print(f"Feature engineering: {feature_engineering} "
          f"(pasos numéricos: {[s for s, _ in num_steps]})")

    preprocessor = ColumnTransformer([
        ("num", numeric_transformer, NUM_COLS),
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
    packages_to_install=_SCI_STACK + [
        "lightgbm>=4.4",
        "optuna>=3.6",
        "google-cloud-aiplatform>=1.60",
        "google-cloud-storage>=2.16",
    ],
)
def train_lightgbm(
    train_data: Input[Dataset],
    target_col: str,
    # Valores de referencia: usados como fallback cuando no hay champion
    n_estimators: int,
    learning_rate: float,
    num_leaves: int,
    random_state: int,
    # Estrategia de hiperparámetros: "inherit" | "search" | "fixed"
    hp_strategy: str,
    model_display_name: str,
    project_id: str,
    region: str,
    config_json: str,
    model_artifact: Output[Model],
) -> None:
    """
    Entrena LightGBM con estrategia de hiperparámetros configurable:

    "inherit" → retrain urgente (drift detectado):
        Lee los parámetros del modelo champion en Vertex AI Model Registry.
        Si no existe champion, usa los valores de referencia de la config.

    "search"  → retrain periódico planificado:
        Búsqueda Bayesiana completa con Optuna TPE sobre el espacio definido
        en HPSearchSpace.

    "fixed"   → usa exactamente los hiperparámetros recibidos (experimentos
        con params explícitos, sin herencia ni búsqueda).

    En todos los casos guarda lgbm_params.json en el artifact dir para que
    el siguiente retrain pueda leer los parámetros usados.
    """
    import json
    import pandas as pd
    import joblib
    import lightgbm as lgb
    from pathlib import Path
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import roc_auc_score

    df = pd.read_parquet(train_data.path)
    X_all = df.drop(columns=[target_col]).values
    y_all = df[target_col].values

    neg = (y_all == 0).sum()
    pos = (y_all == 1).sum()
    scale_pos_weight = neg / pos
    print(f"Distribución: {neg:,} negativos / {pos:,} positivos  (spw={scale_pos_weight:.2f})")

    X_tr, X_val, y_tr, y_val = train_test_split(
        X_all, y_all, test_size=0.15, stratify=y_all, random_state=random_state
    )

    # ── Resolución de hiperparámetros ─────────────────────────────────────────
    res_n_est  = n_estimators
    res_lr     = learning_rate
    res_leaves = num_leaves
    res_mcs    = 50
    param_source = "fixed" if hp_strategy == "fixed" else "config_fallback"

    if hp_strategy == "inherit":
        # Intentar heredar params del champion en Model Registry
        try:
            from google.cloud import aiplatform, storage as gcs_storage
            aiplatform.init(project=project_id, location=region)
            all_versions = aiplatform.Model.list(
                filter=f'display_name="{model_display_name}"',
                project=project_id,
                location=region,
            )
            champion = None
            for m in all_versions:
                if "champion" in (m.version_aliases or []):
                    champion = m
                    break

            if champion is not None:
                artifact_uri = champion.artifact_uri   # gs://bucket/prefix
                bucket_name, blob_prefix = artifact_uri.replace("gs://", "").split("/", 1)
                params_blob = (
                    gcs_storage.Client(project=project_id)
                    .bucket(bucket_name)
                    .blob(f"{blob_prefix}/lgbm_params.json")
                )
                if params_blob.exists():
                    saved = json.loads(params_blob.download_as_text())
                    res_n_est  = saved["n_estimators"]
                    res_lr     = saved["learning_rate"]
                    res_leaves = saved["num_leaves"]
                    res_mcs    = saved.get("min_child_samples", 50)
                    param_source = "champion"
                    print(f"[INHERIT] Params del champion '{model_display_name}':")
                    print(f"  n_estimators={res_n_est}, lr={res_lr:.4f}, "
                          f"num_leaves={res_leaves}, min_child_samples={res_mcs}")
                else:
                    print("[INHERIT] Champion existe pero sin lgbm_params.json → usando config")
            else:
                print(f"[INHERIT] Sin champion para '{model_display_name}' → usando config")
        except Exception as exc:
            print(f"[INHERIT] Error leyendo champion ({exc}) → usando config")

    elif hp_strategy == "search":
        # Búsqueda Bayesiana completa con Optuna TPE
        import optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)

        hp = json.loads(config_json).get("hp_search", {})
        n_trials  = hp.get("n_trials", 30)
        n_est_min = hp.get("n_estimators_min", 200)
        n_est_max = hp.get("n_estimators_max", 1500)
        lr_min    = hp.get("learning_rate_min", 0.01)
        lr_max    = hp.get("learning_rate_max", 0.30)
        nl_min    = hp.get("num_leaves_min", 20)
        nl_max    = hp.get("num_leaves_max", 200)
        mcs_min   = hp.get("min_child_samples_min", 20)
        mcs_max   = hp.get("min_child_samples_max", 200)

        print(f"[HP SEARCH] Búsqueda Optuna TPE: {n_trials} trials")

        def objective(trial):
            mdl = lgb.LGBMClassifier(
                n_estimators      = trial.suggest_int("n_estimators", n_est_min, n_est_max),
                learning_rate     = trial.suggest_float("learning_rate", lr_min, lr_max, log=True),
                num_leaves        = trial.suggest_int("num_leaves", nl_min, nl_max),
                min_child_samples = trial.suggest_int("min_child_samples", mcs_min, mcs_max),
                subsample         = 0.8,
                colsample_bytree  = 0.8,
                scale_pos_weight  = scale_pos_weight,
                random_state      = random_state,
                n_jobs            = -1,
                verbose           = -1,
            )
            mdl.fit(
                X_tr, y_tr,
                eval_set=[(X_val, y_val)],
                callbacks=[lgb.early_stopping(50, verbose=False)],
            )
            return roc_auc_score(y_val, mdl.predict_proba(X_val)[:, 1])

        study = optuna.create_study(
            direction="maximize",
            sampler=optuna.samplers.TPESampler(seed=random_state),
        )
        study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

        best = study.best_params
        res_n_est  = best["n_estimators"]
        res_lr     = best["learning_rate"]
        res_leaves = best["num_leaves"]
        res_mcs    = best["min_child_samples"]
        param_source = f"optuna_auc_{study.best_value:.4f}_{n_trials}trials"

        print(f"[HP SEARCH] Mejor AUC={study.best_value:.4f}")
        print(f"  n_estimators={res_n_est}, lr={res_lr:.4f}, "
              f"num_leaves={res_leaves}, min_child_samples={res_mcs}")

    # ── Entrenamiento final ───────────────────────────────────────────────────
    print(f"\n[TRAIN] Fuente de params: {param_source}")
    model = lgb.LGBMClassifier(
        n_estimators      = res_n_est,
        learning_rate     = res_lr,
        num_leaves        = res_leaves,
        min_child_samples = res_mcs,
        subsample         = 0.8,
        colsample_bytree  = 0.8,
        scale_pos_weight  = scale_pos_weight,
        random_state      = random_state,
        n_jobs            = -1,
        verbose           = -1,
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

    # ── Persistir artefactos ──────────────────────────────────────────────────
    out_dir = Path(model_artifact.path)
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out_dir / "model.pkl")

    # Guardar los params resueltos para que el próximo retrain pueda heredarlos
    resolved_params = {
        "n_estimators":      res_n_est,
        "learning_rate":     res_lr,
        "num_leaves":        res_leaves,
        "min_child_samples": res_mcs,
        "param_source":      param_source,
        "n_train_rows":      int(len(df)),
    }
    (out_dir / "lgbm_params.json").write_text(json.dumps(resolved_params, indent=2))
    print(f"Params guardados en artifact dir para herencia futura")


@component(base_image=_BASE_IMAGE, packages_to_install=_SCI_STACK + ["lightgbm>=4.4"])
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
    metrics.log_metric("n_test_rows", int(len(df)))

    # Persistir umbral en el directorio del modelo para que register_model lo lea
    import json
    thr_path = Path(model_artifact.path) / "optimal_threshold.json"
    thr_path.write_text(json.dumps({"lgbm": opt_thr}))

    return auc


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_SCI_STACK + ["google-cloud-aiplatform>=1.60", "lightgbm>=4.4",
                                      "google-cloud-storage>=2.16"],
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
    auto_promote: bool = False,
) -> str:
    """
    Sube el modelo al Vertex AI Model Registry si supera el umbral de AUC.
    Copia el preprocessor al directorio del modelo para que el Cloud Run backend
    pueda descargar ambos artefactos desde un único artifact_uri.
    Gestiona versiones mediante aliases:
      - 'challenger': toda versión recién subida
      - 'champion':   se asigna manualmente (o automáticamente si es el primero)

    Devuelve el resource_name del modelo registrado, o cadena vacía si no pasa el umbral.
    """
    import json
    import shutil
    from pathlib import Path
    from google.cloud import aiplatform

    auc = metrics.metadata.get("roc_auc", 0.0)
    if auc < min_auc_threshold:
        print(f"AUC {auc:.4f} < umbral {min_auc_threshold}. Modelo NO registrado.")
        return ""

    aiplatform.init(project=project_id, location=region)

    model_dir  = Path(model_artifact.path)
    preproc_dir = Path(preprocessor_artifact.path)

    # Copiar preprocessor al directorio del modelo para que ambos queden bajo artifact_uri
    for fname in ["preprocessor.pkl", "feature_names.pkl"]:
        src = preproc_dir / fname
        if src.exists():
            shutil.copy2(src, model_dir / fname)
            print(f"Copiado {fname} → artifact dir del modelo")
        else:
            print(f"[WARN] {fname} no encontrado en preprocessor_artifact")

    opt_thr_path = model_dir / "optimal_threshold.json"
    opt_thr = json.loads(opt_thr_path.read_text()) if opt_thr_path.exists() else {"lgbm": 0.5}

    # Labels con métricas — visibles en la UI de Vertex AI
    labels = {
        "roc_auc":   str(round(auc, 4)).replace(".", "_"),
        "threshold": str(round(opt_thr["lgbm"], 4)).replace(".", "_"),
    }

    # Versionado: para que cada reentrenamiento cree una NUEVA VERSIÓN (v2, v3…)
    # del mismo modelo en lugar de un recurso nuevo, hay que pasar parent_model.
    # Tomamos como raíz del linaje el modelo que tenga el alias 'champion'
    # (robusto a recursos huérfanos de runs anteriores); si no hay, el primero
    # que exista; si no existe ninguno, parent=None → se crea el modelo inicial.
    existing = aiplatform.Model.list(
        filter=f'display_name="{model_display_name}"',
        project=project_id,
        location=region,
    )
    parent_model = None
    if existing:
        champ = next((m for m in existing if "champion" in (m.version_aliases or [])), None)
        parent_model = (champ or existing[0]).resource_name.split("@")[0]
        print(f"Subiendo como nueva versión de: {parent_model}")

    model = aiplatform.Model.upload(
        display_name=model_display_name,
        parent_model=parent_model,               # None → crea modelo nuevo; resource_name → nueva versión
        # Debe ser la URI gs:// del directorio (ya en GCS). Usar .path (/gcs/... por
        # gcsfuse) hace que el SDK lo trate como datos locales e intente crear un
        # bucket de staging, lo que falla con 403 (la SA no tiene buckets.create).
        artifact_uri=model_artifact.uri,         # gs://.../model_artifact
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
    # Gestión de aliases vía ModelRegistry: la API correcta vive en
    # model.versioning_registry, NO en el objeto Model (que no tiene add_version_aliases).
    registry = model.versioning_registry
    registry.add_version_aliases(new_aliases=["challenger"], version=model.version_id)
    print("  Alias asignado: 'challenger'  (promueve a 'champion' tras validación manual)")

    # Si todavía no existe ningún champion, promover esta versión automáticamente.
    # IMPORTANTE: enumerar TODAS las versiones con registry.list_versions(); usar
    # aiplatform.Model.list() solo devuelve la versión por defecto y no "vería" el
    # champion en una versión antigua → re-promovería el challenger por error.
    versions = registry.list_versions()
    has_champion = any("champion" in (v.version_aliases or []) for v in versions)
    if auto_promote or not has_champion:
        registry.add_version_aliases(new_aliases=["champion"], version=model.version_id)
        if auto_promote:
            print("  auto_promote=True → alias 'champion' asignado a esta versión")
        else:
            print("  Sin champion previo → alias 'champion' asignado automáticamente")
    else:
        print("  Ya existe un champion → esta versión queda solo como 'challenger' "
              "(promoción = decisión manual)")

    # "resource_name@version" para que log_training_run pueda extraer la versión
    return f"{model.resource_name.split('@')[0]}@{model.version_id}"


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_SCI_STACK + ["google-cloud-bigquery>=3.20"],
)
def log_training_run(
    model_artifact: Input[Model],
    metrics: Input[Metrics],
    registered_model: str,          # "resource_name@version" o "" si no pasó el umbral
    project_id: str,
    model_name: str,                # cfg.name, p.ej. "impago_credito"
    feature_engineering: str,
    hp_strategy: str,
    train_window_rows: int,
    train_offset_rows: int,
    pipeline_job: str,
) -> None:
    """
    Registra el experimento (hiperparámetros usados, feature engineering,
    ventana de datos y métricas) en ml_monitoring.training_runs para que el
    frontend pueda listar el histórico de entrenamientos por proyecto.
    """
    import json
    import uuid
    from datetime import datetime, timezone
    from pathlib import Path
    from google.cloud import bigquery

    params_path = Path(model_artifact.path) / "lgbm_params.json"
    params = json.loads(params_path.read_text()) if params_path.exists() else {}
    n_train = params.pop("n_train_rows", None)
    param_source = params.pop("param_source", None)

    md = metrics.metadata
    row = {
        "run_id":              uuid.uuid4().hex,
        "model_name":          model_name,
        "created_at":          datetime.now(timezone.utc).isoformat(),
        "feature_engineering": feature_engineering,
        "hp_strategy":         hp_strategy,
        "param_source":        param_source,
        "hyperparams":         json.dumps(params),
        "roc_auc":             md.get("roc_auc"),
        "average_precision":   md.get("average_precision"),
        "gini":                md.get("gini"),
        "optimal_threshold":   md.get("optimal_threshold"),
        "n_train_rows":        int(n_train) if n_train is not None else None,
        # los metadata de KFP llegan como float; BQ INT64 exige enteros
        "n_test_rows":         int(md["n_test_rows"]) if md.get("n_test_rows") is not None else None,
        "train_window_rows":   train_window_rows,
        "train_offset_rows":   train_offset_rows,
        "registered":          bool(registered_model),
        "model_version":       registered_model.split("@")[-1] if registered_model else None,
        "pipeline_job":        pipeline_job,
    }

    # El logging del experimento no debe tumbar un entrenamiento ya completado
    # (p.ej. si la SA del pipeline no tiene permiso de escritura en ml_monitoring).
    table_id = f"{project_id}.ml_monitoring.training_runs"
    try:
        errors = bigquery.Client(project=project_id).insert_rows_json(table_id, [row])
        if errors:
            raise RuntimeError(str(errors))
        print(f"Experimento registrado en {table_id}: "
              f"auc={row['roc_auc']}, fe={feature_engineering}, hp={row['hyperparams']}")
    except Exception as exc:
        print(f"[WARN] No se pudo registrar el experimento en {table_id}: {exc}")


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_SCI_STACK + ["google-cloud-storage>=2.16"],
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
