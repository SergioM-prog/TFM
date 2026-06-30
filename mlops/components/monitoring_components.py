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
    new_data: Output[Dataset],
) -> int:
    """
    Lee el siguiente batch de datos de producción desde BigQuery usando un watermark
    de offset de filas (número de filas ya procesadas en ejecuciones anteriores).
    El watermark se actualiza al final del componente.
    Devuelve el número de filas nuevas cargadas.
    """
    import json
    import io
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

    # Consultar BigQuery con LIMIT/OFFSET para simular llegada de nuevos datos
    bq_client = bigquery.Client(project=project_id)
    query = f"""
        SELECT * EXCEPT({target_col})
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

    df.to_parquet(new_data.path, index=False)

    # Actualizar watermark
    new_offset = {"offset": offset + n}
    wm_blob.upload_from_string(json.dumps(new_offset), content_type="application/json")
    print(f"Watermark actualizado → offset {new_offset['offset']:,}")
    return n


@component(
    base_image=_BASE_IMAGE,
    packages_to_install=_PANDAS + [
        "evidently>=0.4.30",
        "google-cloud-storage>=2.16",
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
    import pandas as pd
    from google.cloud import storage
    from evidently import ColumnMapping
    from evidently.report import Report
    from evidently.metric_preset import DataDriftPreset, DataQualityPreset
    from evidently.metrics import DatasetDriftMetric, DatasetMissingValuesMetric

    d          = json.loads(config_json)
    cat_cols   = d["cat_cols"]
    target_col = d["target_col"]
    drift_cfg  = d["drift"]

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
    reference   = reference[common_cols]
    current     = current[common_cols]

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
    packages_to_install=["google-cloud-aiplatform>=1.60", "google-cloud-storage>=2.16"],
)
def decide_and_trigger_retrain(
    drift_metrics: Input[Metrics],
    config_json: str,
    project_id: str,
    region: str,
    pipeline_yaml_gcs_uri: str,   # gs://.../impago_pipeline.yaml (compilado previamente)
    pipeline_root: str,
    env: str,
) -> str:
    """
    Evalúa las métricas de drift contra los umbrales de la config.
    Si se supera el umbral → lanza el pipeline de entrenamiento en Vertex AI Pipelines.
    Devuelve 'retrain' o 'skip'.
    """
    import json
    from datetime import datetime
    from google.cloud import aiplatform, storage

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
              "No es necesario reentrenar.")
        return "skip"

    print(f"Drift supera el umbral ({share_drifted:.0%} >= {threshold:.0%}). "
          "Lanzando pipeline de reentrenamiento...")

    # Estrategia B: retrain por drift siempre hereda params del champion
    # (respuesta rápida; el retrain periódico planificado hace la búsqueda completa)
    retrain_config = json.loads(config_json)
    retrain_config["inherit_champion_params"] = True
    retrain_config_json = json.dumps(retrain_config)

    # Descargar YAML del pipeline desde GCS
    bkt_name, blob_path = pipeline_yaml_gcs_uri.replace("gs://", "").split("/", 1)
    gcs    = storage.Client(project=project_id)
    yaml   = gcs.bucket(bkt_name).blob(blob_path).download_as_bytes()
    local_yaml = "/tmp/pipeline.yaml"
    with open(local_yaml, "wb") as f:
        f.write(yaml)

    aiplatform.init(project=project_id, location=region)

    # Construir todos los parámetros que requiere training_pipeline
    # (ahora pasan como campos individuales, no solo config_json)
    lgbm = retrain_config.get("lgbm", {})
    reference_gcs_uri = f"{pipeline_root}/{retrain_config['name']}/reference_sample.parquet"

    job = aiplatform.PipelineJob(
        display_name   = f"{d['name']}-retrain-drift-{datetime.now().strftime('%Y%m%d-%H%M')}",
        template_path  = local_yaml,
        pipeline_root  = pipeline_root,
        parameter_values = {
            "project_id":              project_id,
            "region":                  region,
            "pipeline_root":           pipeline_root,
            "config_json":             retrain_config_json,
            "dataset_name":            retrain_config["name"],
            "bq_dataset":              retrain_config["bq_dataset"],
            "bq_table":                retrain_config["bq_table"],
            "target_col":              retrain_config["target_col"],
            "sim_fraction":            retrain_config.get("sim_fraction", 0.20),
            "test_fraction":           retrain_config.get("test_fraction", 0.125),
            "random_state":            retrain_config.get("random_state", 42),
            "model_display_name":      retrain_config["model_display_name"],
            "min_auc_threshold":       retrain_config.get("min_auc_threshold", 0.65),
            "serving_container":       retrain_config.get("serving_container", ""),
            "n_estimators":            lgbm.get("n_estimators", 1000),
            "learning_rate":           lgbm.get("learning_rate", 0.05),
            "num_leaves":              lgbm.get("num_leaves", 63),
            "inherit_champion_params": True,
            "reference_gcs_uri":       reference_gcs_uri,
        },
        enable_caching = False,
    )
    job.submit()
    print(f"Pipeline de reentrenamiento (inherit params) lanzado: {job.resource_name}")
    return "retrain"
