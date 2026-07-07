"""
Pipeline de monitorización con Evidently AI — detección de drift y reentrenamiento.

Flujo:
  load_reference -> load_new_batch -> run_evidently -> decide_retrain -> [training pipeline]

Regla KFP v2: la función @pipeline se ejecuta en tiempo de compilación para construir el
grafo. No puede ejecutar código Python dependiente de valores en tiempo de ejecución
(json.loads, f-strings sobre parámetros, etc.). Todos los paths GCS se pre-calculan en
el caller antes de crear el PipelineJob.

Lanzamiento manual:
  python -m mlops.pipelines.monitoring_pipeline --project <id> --dataset impago_credito
  python -m mlops.pipelines.monitoring_pipeline --project <id> --compile-only

Programación automática:
  python -m mlops.pipelines.monitoring_pipeline --project <id> \\
      --dataset impago_credito --schedule "0 6 * * 1"   # cada lunes a las 6h UTC
"""
import argparse
import json
from datetime import datetime

import kfp
from kfp.dsl import pipeline
from google.cloud import aiplatform

from mlops.config.dataset_configs import CONFIGS, DatasetPipelineConfig
from mlops.components.monitoring_components import (
    load_reference_data,
    load_new_production_batch,
    run_evidently_drift_report,
    evaluate_champion_performance,
    decide_and_trigger_retrain,
)


# ---------------------------------------------------------------------------
# Pipeline KFP — solo orquesta, no ejecuta lógica de negocio
# ---------------------------------------------------------------------------

@pipeline(
    name="tfm-monitoring",
    description="Detecta drift con Evidently y lanza reentrenamiento si supera el umbral",
)
def monitoring_pipeline(
    # Infraestructura GCP
    project_id: str,
    region: str,
    pipeline_root: str,
    env: str,
    # Config completa — la usan internamente los componentes
    config_json: str,
    # Paths GCS pre-calculados en el caller (no se pueden construir dentro del pipeline)
    reference_gcs_uri: str,          # gs://.../reference_sample.parquet
    watermark_gcs_uri: str,          # gs://.../monitoring_watermark.json
    report_gcs_prefix: str,          # gs://.../drift_reports/ (componente añade timestamp)
    pipeline_yaml_gcs_uri: str,      # gs://.../compiled_pipeline.yaml
    drift_severity: float = 0.0,     # >0 = perturbación sintética del batch (simular drift)
):
    # ── Paso 1: Cargar datos de referencia (muestra del último entrenamiento) ─
    ref_task = load_reference_data(
        project_id        = project_id,
        reference_gcs_uri = reference_gcs_uri,
    )

    # ── Paso 2: Cargar nuevo batch de producción desde BigQuery ───────────────
    new_task = load_new_production_batch(
        project_id        = project_id,
        config_json       = config_json,
        watermark_gcs_uri = watermark_gcs_uri,
        drift_severity    = drift_severity,
    )
    new_task.after(ref_task)

    # ── Paso 3: Ejecutar análisis de drift con Evidently ──────────────────────
    drift_task = run_evidently_drift_report(
        reference_data = ref_task.outputs["reference_data"],
        new_data       = new_task.outputs["new_data"],
        config_json    = config_json,
        project_id     = project_id,
        report_gcs_uri = report_gcs_prefix,
    )

    # ── Paso 3b: Concept drift — performance del champion sobre el batch ─────
    evaluate_champion_performance(
        new_data    = new_task.outputs["new_data"],
        config_json = config_json,
        project_id  = project_id,
        region      = region,
    )

    # ── Paso 4: Decisión de reentrenamiento ───────────────────────────────────
    decide_and_trigger_retrain(
        drift_metrics         = drift_task.outputs["drift_metrics"],
        config_json           = config_json,
        project_id            = project_id,
        region                = region,
        pipeline_yaml_gcs_uri = pipeline_yaml_gcs_uri,
        pipeline_root         = pipeline_root,
        env                   = env,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pipeline_root(project_id: str, cfg: DatasetPipelineConfig, env: str) -> str:
    return f"gs://{project_id}-model-artifacts-bucket-{env}/vertex_pipelines"


def _build_parameter_values(
    project_id: str,
    region: str,
    cfg: DatasetPipelineConfig,
    env: str,
) -> dict:
    """Pre-calcula todos los paths que el pipeline necesita para orquestar."""
    pipeline_root = _pipeline_root(project_id, cfg, env)
    gcs_base      = f"{pipeline_root}/{cfg.name}"
    return {
        "project_id":            project_id,
        "region":                region,
        "pipeline_root":         pipeline_root,
        "env":                   env,
        "config_json":           cfg.to_json(),
        "reference_gcs_uri":     f"{gcs_base}/reference_sample.parquet",
        "watermark_gcs_uri":     f"{gcs_base}/monitoring_watermark.json",
        "report_gcs_prefix":     f"{gcs_base}/drift_reports/",
        "pipeline_yaml_gcs_uri": f"{gcs_base}/compiled_pipeline.yaml",
    }


def compile_monitoring_pipeline(output_path: str = "monitoring_pipeline.yaml") -> None:
    kfp.compiler.Compiler().compile(
        pipeline_func=monitoring_pipeline,
        package_path=output_path,
    )
    print(f"Monitoring pipeline compilado -> {output_path}")


def run_monitoring_pipeline(
    project_id: str,
    region: str,
    cfg: DatasetPipelineConfig,
    env: str = "dev",
    drift_severity: float = 0.0,
    wait: bool = False,
) -> None:
    pipeline_root = _pipeline_root(project_id, cfg, env)
    # staging_bucket explícito: sin él, Vertex crea un bucket cloud-ai-platform-* propio.
    aiplatform.init(project=project_id, location=region, staging_bucket=pipeline_root)
    compile_monitoring_pipeline()

    # Subir el YAML compilado a GCS para que decide_and_trigger_retrain
    # lo use al lanzar el reentrenamiento
    from google.cloud import storage
    gcs_client  = storage.Client(project=project_id)
    bucket_name = f"{project_id}-model-artifacts-bucket-{env}"
    blob_path   = f"vertex_pipelines/{cfg.name}/compiled_pipeline.yaml"
    gcs_client.bucket(bucket_name).blob(blob_path).upload_from_filename(
        "monitoring_pipeline.yaml"
    )
    print(f"YAML subido -> gs://{bucket_name}/{blob_path}")

    params = _build_parameter_values(project_id, region, cfg, env)
    params["drift_severity"] = drift_severity
    job = aiplatform.PipelineJob(
        display_name     = f"{cfg.name}-monitoring-{datetime.now().strftime('%Y%m%d-%H%M')}",
        template_path    = "monitoring_pipeline.yaml",
        pipeline_root    = pipeline_root,
        parameter_values = params,
        enable_caching   = False,
    )
    job.submit()
    print(f"Monitoring pipeline lanzado: {job.resource_name} (severity={drift_severity})")
    print(f"Consola: https://console.cloud.google.com/vertex-ai/pipelines?project={project_id}")
    if wait:
        job.wait()
        print(f"Pipeline finalizado con estado: {job.state}")


# ---------------------------------------------------------------------------
# Programación con Cloud Scheduler
# ---------------------------------------------------------------------------

def schedule_monitoring(
    project_id: str,
    region: str,
    cfg: DatasetPipelineConfig,
    cron_expression: str,
    env: str = "dev",
    service_account: str = None,
) -> None:
    """
    Crea o actualiza un Cloud Scheduler job que lanza el monitoring pipeline
    según el cron especificado. El job llama directamente a la API de
    Vertex AI Pipelines vía HTTP.
    """
    pipeline_root = _pipeline_root(project_id, cfg, env)
    compile_monitoring_pipeline()

    from google.cloud import storage
    gcs_client  = storage.Client(project=project_id)
    bucket_name = f"{project_id}-model-artifacts-bucket-{env}"
    blob_path   = f"vertex_pipelines/{cfg.name}/monitoring_pipeline.yaml"
    gcs_client.bucket(bucket_name).blob(blob_path).upload_from_filename(
        "monitoring_pipeline.yaml"
    )

    pipeline_job_body = {
        "displayName": f"{cfg.name}-monitoring-scheduled",
        "templateUri":  f"gs://{bucket_name}/{blob_path}",
        "pipelineSpec": {},
        "runtimeConfig": {
            "gcsOutputDirectory": pipeline_root,
            "parameterValues":    _build_parameter_values(project_id, region, cfg, env),
        },
    }

    sa = service_account or f"vertex-pipelines@{project_id}.iam.gserviceaccount.com"
    # Import perezoso: solo el scheduling necesita Cloud Scheduler; compilar/
    # publicar los templates no, y así no exige el paquete en ese entorno.
    from google.cloud import scheduler_v1
    scheduler_client = scheduler_v1.CloudSchedulerClient()
    parent     = f"projects/{project_id}/locations/{region}"
    job_name   = f"{parent}/jobs/{cfg.name}-monitoring"
    vertex_url = (
        f"https://{region}-aiplatform.googleapis.com/v1/"
        f"projects/{project_id}/locations/{region}/pipelineJobs"
    )

    scheduler_job = scheduler_v1.Job(
        name      = job_name,
        schedule  = cron_expression,
        time_zone = "UTC",
        http_target = scheduler_v1.HttpTarget(
            uri         = vertex_url,
            http_method = scheduler_v1.HttpMethod.POST,
            body        = json.dumps(pipeline_job_body).encode("utf-8"),
            headers     = {"Content-Type": "application/json"},
            oidc_token  = scheduler_v1.OidcToken(service_account_email=sa),
        ),
    )

    try:
        result = scheduler_client.update_job(job=scheduler_job)
        print(f"Cloud Scheduler job actualizado: {result.name}")
    except Exception:
        result = scheduler_client.create_job(parent=parent, job=scheduler_job)
        print(f"Cloud Scheduler job creado: {result.name}")

    print(f"  Dataset:  {cfg.name}")
    print(f"  Cron:     {cron_expression}  (UTC)")
    print(f"  Pipeline: gs://{bucket_name}/{blob_path}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project",  required=False, default="tfm-ms-497614")
    parser.add_argument("--region",   default="europe-west1")
    parser.add_argument("--env",      default="dev", choices=["dev", "prod"])
    parser.add_argument(
        "--dataset",
        default="impago_credito",
        choices=list(CONFIGS.keys()),
    )
    parser.add_argument(
        "--schedule",
        default=None,
        help="Expresión cron para Cloud Scheduler (ej: '0 6 * * 1'). "
             "Si se omite, lanza el pipeline una sola vez.",
    )
    parser.add_argument("--compile-only", action="store_true")
    parser.add_argument("--drift-severity", type=float, default=0.0,
                        help="Perturbación sintética del batch (0 = sin simulación)")
    parser.add_argument("--wait", action="store_true",
                        help="Bloquear hasta que el pipeline termine")
    parser.add_argument(
        "--service-account",
        default=None,
        help="SA para Cloud Scheduler (por defecto: vertex-pipelines@PROJECT.iam.gserviceaccount.com)",
    )
    args = parser.parse_args()

    cfg = CONFIGS[args.dataset]

    if args.compile_only:
        compile_monitoring_pipeline()
    elif args.schedule:
        schedule_monitoring(
            project_id      = args.project,
            region          = args.region,
            cfg             = cfg,
            cron_expression = args.schedule,
            env             = args.env,
            service_account = args.service_account,
        )
    else:
        run_monitoring_pipeline(
            project_id     = args.project,
            region         = args.region,
            cfg            = cfg,
            env            = args.env,
            drift_severity = args.drift_severity,
            wait           = args.wait,
        )
