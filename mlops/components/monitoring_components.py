"""
Componentes KFP v2 para el pipeline de monitorización con Evidently AI.

Flujo:
  load_reference → load_new_batch → run_evidently → decide_retrain → [trigger_pipeline]

Cada componente recibe la configuración del dataset como JSON (DatasetPipelineConfig.to_json())
para ser completamente agnóstico al dataset concreto.
"""
from kfp.dsl import component, Dataset, Model, Metrics, HTML, Output, Input

# La imagen prebuilt de Vertex (scikit-learn-cpu.1-3) fue retirada por Google.
# Usamos una imagen Python pública estable y declaramos las dependencias por componente.
_BASE_IMAGE = "python:3.10"

# pandas/numpy compartidos (evidently fija scikit-learn/numpy por su cuenta).
_PANDAS = ["pandas>=2.0,<2.3", "numpy<2.0", "pyarrow>=15.0"]


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_PANDAS + [
        "google-cloud-storage>=2.16",
        "google-cloud-bigquery[pandas]>=3.20",
    ],
)
def load_reference_data(
    project_id: str,
    reference_gcs_uri: str,   # gs://.../reference_sample.parquet (guardado en el training pipeline)
    reference_data: Output[Dataset],
) -> int:
    """
    Carga el sample de referencia guardado durante el último entrenamiento.
    Devuelve el número de filas cargadas (0 si no existe todavía).
    """
    from google.cloud import storage
    import pandas as pd
    import io

    bucket_name, blob_path = reference_gcs_uri.replace("gs://", "").split("/", 1)
    client = storage.Client(project=project_id)
    bucket = client.bucket(bucket_name)
    blob   = bucket.blob(blob_path)

    if not blob.exists():
        print(f"[WARN] No existe referencia en {reference_gcs_uri}. "
              "Ejecuta primero el training pipeline.")
        pd.DataFrame().to_parquet(reference_data.path, index=False)
        return 0

    data = blob.download_as_bytes()
    df   = pd.read_parquet(io.BytesIO(data))
    df.to_parquet(reference_data.path, index=False)
    print(f"Referencia cargada: {len(df):,} filas desde {reference_gcs_uri}")
    return len(df)


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_PANDAS + [
        "google-cloud-bigquery[pandas]>=3.20",
        "google-cloud-storage>=2.16",
    ],
)
def load_new_production_batch(
    project_id: str,
    config_json: str,            # DatasetPipelineConfig serializado
    watermark_gcs_uri: str,      # gs://.../watermark.json  (offset de filas ya procesadas)
    drift_severity: float,       # 0 = datos tal cual; >0 = perturbación sintética
    new_data: Output[Dataset],
) -> int:
    """
    Lee el siguiente batch de datos de producción desde BigQuery usando un watermark
    de offset de filas (número de filas ya procesadas en ejecuciones anteriores).
    El watermark se actualiza al final del componente.

    Si drift_severity > 0 se aplica una perturbación sintética al batch para
    simular drift de producción: desplazamiento y escalado de las numéricas
    proporcional a la severidad, y concentración de las categóricas hacia su
    moda. El target (si existe) no se toca, de modo que la relación X→y se
    degrada y el drift también es observable como concept drift.

    Devuelve el número de filas nuevas cargadas.
    """
    import json
    import io
    import numpy as np
    import pandas as pd
    from google.cloud import bigquery, storage

    # Deserializar config
    d     = json.loads(config_json)
    drift = d["drift"]
    batch_size   = drift["monitoring_batch_size"]
    min_new_rows = drift["min_new_rows"]
    bq_dataset   = d["bq_dataset"]
    bq_table     = d["bq_table"]
    target_col   = d["target_col"]

    # Leer watermark actual
    bkt_name, blob_path = watermark_gcs_uri.replace("gs://", "").split("/", 1)
    gcs_client = storage.Client(project=project_id)
    wm_blob    = gcs_client.bucket(bkt_name).blob(blob_path)
    offset     = json.loads(wm_blob.download_as_text())["offset"] if wm_blob.exists() else 0

    # Consultar BigQuery con LIMIT/OFFSET para simular llegada de nuevos datos.
    # Se conserva el target (si existe) para poder evaluar concept drift.
    bq_client = bigquery.Client(project=project_id)
    query = f"""
        SELECT *
        FROM `{project_id}.{bq_dataset}.{bq_table}`
        LIMIT {batch_size} OFFSET {offset}
    """
    print(f"BQ query (offset={offset:,}, batch={batch_size:,}):\n{query.strip()}")
    df = bq_client.query(query).to_dataframe()
    n  = len(df)
    print(f"Filas nuevas cargadas: {n:,}")

    if n < min_new_rows:
        print(f"[WARN] Solo {n} filas nuevas (mínimo requerido: {min_new_rows}). "
              "Omitiendo análisis de drift.")
        pd.DataFrame().to_parquet(new_data.path, index=False)
        return 0

    if drift_severity > 0:
        rng      = np.random.default_rng(offset + 1)
        cat_cols = d.get("cat_cols", [])
        sev      = float(drift_severity)
        for col in df.columns:
            if col == target_col:
                continue
            if col in cat_cols:
                # concentrar la distribución hacia la moda
                p = min(0.35 * sev, 0.9)
                mask = rng.random(n) < p
                if mask.any() and not df[col].mode().empty:
                    df.loc[mask, col] = df[col].mode().iloc[0]
            elif pd.api.types.is_numeric_dtype(df[col]):
                vals = df[col].astype("float64")
                std  = float(vals.std()) or 1.0
                df[col] = vals * (1 + 0.15 * sev) + 0.5 * sev * std
        print(f"[SIMULACIÓN] Perturbación aplicada con severidad {sev}")

    df.to_parquet(new_data.path, index=False)

    # Actualizar watermark
    new_offset = {"offset": offset + n}
    wm_blob.upload_from_string(json.dumps(new_offset), content_type="application/json")
    print(f"Watermark actualizado → offset {new_offset['offset']:,}")
    return n


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_PANDAS + [
        "evidently>=0.4.30,<0.5",          # el código usa la API 0.4.x (evidently.report)
        "google-cloud-storage>=2.16",
        "google-cloud-bigquery>=3.20",
    ],
)
def run_evidently_drift_report(
    reference_data: Input[Dataset],
    new_data: Input[Dataset],
    config_json: str,
    project_id: str,
    report_gcs_uri: str,         # gs://.../drift_report_YYYYMMDD.html
    drift_report_html: Output[HTML],
    drift_metrics: Output[Metrics],
) -> None:
    """
    Ejecuta Evidently DataDriftPreset comparando:
      - reference_data: muestra del set de entrenamiento
      - new_data: batch de producción actual

    Emite métricas de drift estructuradas y guarda el informe HTML en GCS.
    Los umbrales de test estadístico se leen de la config para ser
    independientes del dataset.
    """
    import json
    import io
    import uuid
    from datetime import datetime, timezone
    import numpy as np
    import pandas as pd
    from google.cloud import storage, bigquery
    from evidently import ColumnMapping
    from evidently.report import Report
    from evidently.metric_preset import DataDriftPreset, DataQualityPreset
    from evidently.metrics import (
        DatasetDriftMetric, DatasetMissingValuesMetric, DataDriftTable,
    )

    d          = json.loads(config_json)
    cat_cols   = d["cat_cols"]
    target_col = d["target_col"]
    drift_cfg  = d["drift"]
    model_name = d["name"]                       # p.ej. "impago_credito"
    run_id     = uuid.uuid4().hex                 # id único de esta ejecución de monitorización
    evaluated_at = datetime.now(timezone.utc).isoformat()

    reference = pd.read_parquet(reference_data.path)
    current   = pd.read_parquet(new_data.path)

    if reference.empty or current.empty:
        print("[SKIP] Datos insuficientes para el análisis de drift.")
        drift_metrics.log_metric("drift_detected", 0)
        drift_metrics.log_metric("share_drifted_features", 0.0)
        drift_metrics.log_metric("n_drifted_features", 0)
        drift_metrics.log_metric("skipped", 1)
        return

    # Alinear columnas (ignorar las que no estén en referencia)
    common_cols = [c for c in reference.columns if c in current.columns and c != target_col]
    reference   = reference[common_cols].copy()
    current     = current[common_cols].copy()

    # Evidently no soporta los dtypes nullable de pandas (Int64/Float64/boolean/string)
    # que devuelve BigQuery.to_dataframe(); convertir a dtypes numpy estándar.
    for _df in (reference, current):
        for _c in _df.columns:
            _dt = str(_df[_c].dtype)
            if _dt in ("Int64", "Float64", "boolean"):
                _df[_c] = _df[_c].astype("float64")
            elif _dt == "string":
                _df[_c] = _df[_c].astype(object)

    # Los inf (ratios con división por cero) rompen el histograma de Evidently;
    # se tratan como faltantes (igual que en el preprocesado de entrenamiento).
    reference.replace([np.inf, -np.inf], np.nan, inplace=True)
    current.replace([np.inf, -np.inf], np.nan, inplace=True)

    num_cols = [c for c in common_cols if c not in cat_cols]

    column_mapping = ColumnMapping(
        target          = None,   # sin label en producción
        numerical_features   = num_cols,
        categorical_features = [c for c in cat_cols if c in common_cols],
    )

    # Configurar tests estadísticos por tipo de variable desde la config
    data_drift_preset = DataDriftPreset(
        stattest             = drift_cfg["stattest"],
        stattest_threshold   = drift_cfg["stattest_threshold"],
        cat_stattest         = drift_cfg["cat_stattest"],
        cat_stattest_threshold = drift_cfg["cat_stattest_threshold"],
    )

    report = Report(metrics=[
        DatasetDriftMetric(),
        DatasetMissingValuesMetric(),
        # detalle por-columna (drift_by_columns) → BQ, con los mismos tests que el preset
        DataDriftTable(
            stattest               = drift_cfg["stattest"],
            stattest_threshold     = drift_cfg["stattest_threshold"],
            cat_stattest           = drift_cfg["cat_stattest"],
            cat_stattest_threshold = drift_cfg["cat_stattest_threshold"],
        ),
        data_drift_preset,
        DataQualityPreset(),
    ])

    report.run(
        reference_data = reference,
        current_data   = current,
        column_mapping = column_mapping,
    )

    # ── Extraer métricas estructuradas ───────────────────────────────────────
    result = report.as_dict()
    drift_result    = result["metrics"][0]["result"]
    n_drifted       = drift_result.get("number_of_drifted_columns", 0)
    n_total         = drift_result.get("number_of_columns", len(common_cols))
    share_drifted   = drift_result.get("share_of_drifted_columns", n_drifted / max(n_total, 1))
    dataset_drifted = drift_result.get("dataset_drift", False)

    drift_metrics.log_metric("drift_detected",          int(dataset_drifted))
    drift_metrics.log_metric("share_drifted_features",  round(share_drifted, 4))
    drift_metrics.log_metric("n_drifted_features",      n_drifted)
    drift_metrics.log_metric("n_total_features",        n_total)
    drift_metrics.log_metric("reference_rows",          len(reference))
    drift_metrics.log_metric("current_rows",            len(current))
    drift_metrics.log_metric("skipped",                 0)

    print(f"Drift detectado: {dataset_drifted}")
    print(f"Features derivadas: {n_drifted}/{n_total} ({share_drifted*100:.1f}%)")

    # ── Persistir drift por-feature en BigQuery (ml_monitoring.data_drift) ────
    # Esquema definido en Terraform: una fila por feature evaluada en este run.
    drift_by_columns = {}
    for m in result["metrics"]:
        res = m.get("result", {}) or {}
        if "drift_by_columns" in res:
            drift_by_columns = res["drift_by_columns"]
            break

    import math

    def _finite(x, ndigits=None):
        # BigQuery insertAll usa JSON, que NO admite Infinity/NaN → convertir a None (null).
        if x is None:
            return None
        try:
            xf = float(x)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(xf):
            return None
        return round(xf, ndigits) if ndigits is not None else xf

    rows = []
    for col, info in drift_by_columns.items():
        is_num = info.get("column_type") == "num"
        rows.append({
            "run_id":         run_id,
            "model_name":     model_name,
            "evaluated_at":   evaluated_at,
            "feature_name":   col,
            "feature_type":   "numerical" if is_num else "categorical",
            "drift_detected": bool(info.get("drift_detected")),
            "drift_score":    _finite(info.get("drift_score"), 6),
            "drift_metric":   info.get("stattest_name"),
            "threshold":      _finite(info.get("stattest_threshold")),
            "reference_mean": _finite(reference[col].mean()) if is_num and col in reference else None,
            "current_mean":   _finite(current[col].mean())   if is_num and col in current   else None,
            "reference_std":  _finite(reference[col].std())  if is_num and col in reference else None,
            "current_std":    _finite(current[col].std())    if is_num and col in current   else None,
        })

    if rows:
        table_id = f"{project_id}.ml_monitoring.data_drift"
        bq = bigquery.Client(project=project_id)
        errors = bq.insert_rows_json(table_id, rows)
        if errors:
            raise RuntimeError(f"Error insertando en {table_id}: {errors}")
        print(f"Persistidas {len(rows)} filas de drift en {table_id} (run_id={run_id})")
    else:
        print("[WARN] Evidently no devolvió drift_by_columns; nada que persistir en BQ.")

    # ── Guardar HTML ─────────────────────────────────────────────────────────
    html_str = report.get_html()
    with open(drift_report_html.path, "w", encoding="utf-8") as f:
        f.write(html_str)

    # También subir a GCS para consulta fuera de Vertex AI
    bkt_name, blob_path = report_gcs_uri.replace("gs://", "").split("/", 1)
    gcs = storage.Client(project=project_id)
    gcs.bucket(bkt_name).blob(blob_path).upload_from_string(
        html_str.encode("utf-8"), content_type="text/html"
    )
    print(f"Informe HTML guardado → {report_gcs_uri}")


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_PANDAS + [
        # sklearn fijado a 1.3.x para poder deserializar el preprocessor del training
        "scikit-learn~=1.3.2",
        "lightgbm>=4.4",
        "joblib>=1.3",
        "google-cloud-aiplatform>=1.60",
        "google-cloud-storage>=2.16",
        "google-cloud-bigquery>=3.20",
    ],
)
def evaluate_champion_performance(
    new_data: Input[Dataset],
    config_json: str,
    project_id: str,
    region: str,
) -> None:
    """
    Concept drift: evalúa el modelo champion sobre el batch de producción
    actual (que conserva el target) y persiste las métricas en
    ml_monitoring.model_performance. La degradación de estas métricas a lo
    largo de los batches es la serie de concept drift que muestra el frontend.
    """
    import json
    import tempfile
    import uuid
    from datetime import datetime, timezone
    from pathlib import Path

    import joblib
    import numpy as np
    import pandas as pd
    from google.cloud import aiplatform, bigquery, storage
    from sklearn.metrics import (
        accuracy_score, f1_score, precision_score, recall_score, roc_auc_score,
    )

    d          = json.loads(config_json)
    target_col = d["target_col"]
    model_name = d["name"]
    display    = d["model_display_name"]
    min_auc    = d.get("min_auc_threshold", 0.65)

    df = pd.read_parquet(new_data.path)
    if df.empty or target_col not in df.columns:
        print("[SKIP] Batch vacío o sin target: no se puede evaluar concept drift.")
        return

    aiplatform.init(project=project_id, location=region)
    champion = next(
        (m for m in aiplatform.Model.list(
            filter=f'display_name="{display}"', project=project_id, location=region)
         if "champion" in (m.version_aliases or [])),
        None,
    )
    if champion is None:
        print(f"[SKIP] No hay champion para '{display}'.")
        return

    # Descargar artefactos del champion (model.pkl + preprocessor.pkl + feature_names.pkl)
    bkt_name, prefix = champion.artifact_uri.replace("gs://", "").split("/", 1)
    bucket  = storage.Client(project=project_id).bucket(bkt_name)
    tmp     = Path(tempfile.mkdtemp())
    for fname in ["model.pkl", "preprocessor.pkl", "feature_names.pkl"]:
        bucket.blob(f"{prefix}/{fname}").download_to_filename(tmp / fname)
    model         = joblib.load(tmp / "model.pkl")
    preprocessor  = joblib.load(tmp / "preprocessor.pkl")
    feature_names = joblib.load(tmp / "feature_names.pkl")

    df = df.dropna(subset=[target_col])
    y  = pd.to_numeric(df[target_col], errors="coerce").fillna(0).astype(int).values

    X_df = df.reindex(columns=feature_names)
    # dtypes nullable de BigQuery → dtypes numpy que entiende sklearn 1.3
    for c in X_df.columns:
        dt = str(X_df[c].dtype)
        if dt in ("Int64", "Float64", "boolean"):
            X_df[c] = X_df[c].astype("float64")
        elif dt == "string":
            X_df[c] = X_df[c].astype(object)
    num_cols = X_df.select_dtypes(include="number").columns
    X_df[num_cols] = X_df[num_cols].replace([np.inf, -np.inf], np.nan)
    X = preprocessor.transform(X_df)

    thr_env = (champion.container_spec.env if champion.container_spec else None) or []
    threshold = next(
        (float(e.value) for e in thr_env if e.name == "OPTIMAL_THRESHOLD"), 0.5
    )
    proba = model.predict_proba(X)[:, 1]
    pred  = (proba >= threshold).astype(int)

    auc = float(roc_auc_score(y, proba)) if len(np.unique(y)) > 1 else None
    row = {
        "run_id":         uuid.uuid4().hex,
        "model_name":     model_name,
        "model_version":  f"v{champion.version_id}",
        "evaluated_at":   datetime.now(timezone.utc).isoformat(),
        "n_samples":      int(len(y)),
        "f1_score":       float(f1_score(y, pred, zero_division=0)),
        "precision":      float(precision_score(y, pred, zero_division=0)),
        "recall":         float(recall_score(y, pred, zero_division=0)),
        "roc_auc":        auc,
        "accuracy":       float(accuracy_score(y, pred)),
        "alert_triggered": bool(auc is not None and auc < min_auc),
        "alert_reason":   (f"ROC-AUC {auc:.4f} < umbral {min_auc}"
                           if auc is not None and auc < min_auc else None),
    }
    table_id = f"{project_id}.ml_monitoring.model_performance"
    errors = bigquery.Client(project=project_id).insert_rows_json(table_id, [row])
    if errors:
        raise RuntimeError(f"Error insertando en {table_id}: {errors}")
    print(f"Performance del champion v{champion.version_id} sobre {len(y):,} filas: "
          f"AUC={auc}, F1={row['f1_score']:.4f} → {table_id}")


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=["google-cloud-aiplatform>=1.60", "google-cloud-storage>=2.16"],
)
def decide_and_trigger_retrain(
    drift_metrics: Input[Metrics],
    config_json: str,
    project_id: str,
    region: str,
    pipeline_yaml_gcs_uri: str,   # (reservado) ya no se usa: el retrain lo dispara el usuario
    pipeline_root: str,
    env: str,
) -> str:
    """
    Evalúa las métricas de drift contra los umbrales de la config y EMITE UNA
    RECOMENDACIÓN; NO dispara reentrenamiento.

    El reentrenamiento es siempre una decisión del usuario (se lanza desde el
    frontend vía el endpoint del backend). Este componente solo registra el
    veredicto para que el front pueda mostrar la alerta correspondiente.

    Devuelve: 'retrain_recommended' | 'no_drift' | 'skip'.
    """
    import json

    d         = json.loads(config_json)
    drift_cfg = d["drift"]
    threshold = drift_cfg["drift_share_threshold"]

    skipped       = drift_metrics.metadata.get("skipped", 1)
    share_drifted = drift_metrics.metadata.get("share_drifted_features", 0.0)
    n_drifted     = drift_metrics.metadata.get("n_drifted_features", 0)
    dataset_drift = drift_metrics.metadata.get("drift_detected", 0)

    print(f"Config drift threshold:  {threshold:.0%}")
    print(f"Share drifted features:  {share_drifted:.0%}  ({n_drifted} features)")
    print(f"Dataset drift flag:      {bool(dataset_drift)}")

    if skipped:
        print("[SKIP] Análisis omitido por datos insuficientes. No se reentrena.")
        return "skip"

    should_retrain = (share_drifted >= threshold) or bool(dataset_drift)

    if not should_retrain:
        print(f"Drift por debajo del umbral ({share_drifted:.0%} < {threshold:.0%}). "
              "Sin recomendación de reentrenamiento.")
        return "no_drift"

    print(f"Drift supera el umbral ({share_drifted:.0%} >= {threshold:.0%}). "
          "RECOMENDACIÓN: reentrenar. (El disparo es decisión del usuario desde el frontend.)")
    return "retrain_recommended"
