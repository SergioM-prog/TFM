"""
Pipeline de entrenamiento/reentrenamiento en Vertex AI Pipelines.

Flujo:
  BigQuery (dbt) → extract → save_reference → preprocess+split
                → train → evaluate → register

Regla KFP v2: la función @pipeline se ejecuta en tiempo de compilación
para construir el grafo de componentes. No puede ejecutar código Python
dependiente de valores en tiempo de ejecución (json.loads, f-strings sobre
parámetros, etc.). Todos los valores necesarios para orquestar el grafo se
pasan como parámetros individuales al pipeline; el JSON completo de config
viaja a los componentes que lo necesitan internamente.

Lanzamiento:
  python -m mlops.pipelines.training_pipeline --compile-only
  python -m mlops.pipelines.training_pipeline --project <id> --dataset impago_credito
"""
import argparse
import json
from datetime import datetime

import kfp
from kfp import dsl
from kfp.dsl import pipeline
from google.cloud import aiplatform

from mlops.config.dataset_configs import CONFIGS, DatasetPipelineConfig
from mlops.components.training_components import (
    extract_from_bigquery,
    preprocess_and_split,
    train_lightgbm,
    evaluate_model,
    register_model_to_registry,
    save_reference_sample,
    log_training_run,
)


# ---------------------------------------------------------------------------
# Pipeline KFP — solo orquesta, no ejecuta lógica de negocio
# ---------------------------------------------------------------------------

@pipeline(
    name="tfm-training",
    description="Entrena y registra un modelo LightGBM desde BigQuery (dataset-agnostic)",
)
def training_pipeline(
    # Infraestructura GCP
    project_id: str,
    region: str,
    pipeline_root: str,
    # Config completa en JSON — la usan internamente los componentes
    config_json: str,
    # Parámetros de orquestación (extraídos del config en el caller, antes de compilar)
    dataset_name: str,
    bq_dataset: str,
    bq_table: str,
    target_col: str,
    cat_cols_json: str,              # columnas categóricas del dataset (JSON list)
    sim_fraction: float,
    test_fraction: float,
    random_state: int,
    model_display_name: str,
    min_auc_threshold: float,
    serving_container: str,
    n_estimators: int,
    learning_rate: float,
    num_leaves: int,
    hp_strategy: str,                # "inherit" | "search" | "fixed"
    feature_engineering: str,        # "baseline" | "scaled" | "log_scaled"
    train_window_rows: int,          # 0 = tabla completa
    window_watermark_gcs_uri: str,   # watermark de monitorización (ventana móvil)
    reference_gcs_uri: str,          # gs://.../reference_sample.parquet (pre-calculada)
    train_window_mode: str,          # "full" | "window" | "first_pct" | "last_pct"
    train_window_fraction: float,    # fracción (0-1) para first_pct/last_pct
    auto_promote: bool,              # True → promover a champion automáticamente
):
    # ── Paso 1: Extraer datos desde BigQuery ──────────────────────────────────
    extract_task = extract_from_bigquery(
        project_id               = project_id,
        bq_dataset               = bq_dataset,
        bq_table                 = bq_table,
        target_col               = target_col,
        sim_fraction             = sim_fraction,
        random_state             = random_state,
        train_window_rows        = train_window_rows,
        window_watermark_gcs_uri = window_watermark_gcs_uri,
        train_window_mode        = train_window_mode,
        train_window_fraction    = train_window_fraction,
    )
    # La tabla completa se carga en pandas (varios GB); la máquina por defecto
    # (e2-standard-4, 16 GB) provoca OOM. Vertex mapea estos límites a una máquina mayor.
    extract_task.set_cpu_limit("4").set_memory_limit("32G")

    # ── Paso 2: Guardar muestra de referencia (en paralelo con preprocess) ────
    ref_task = save_reference_sample(
        train_test_data   = extract_task.outputs["train_test_data"],
        project_id        = project_id,
        reference_gcs_uri = reference_gcs_uri,
        sample_size       = 20_000,
        random_state      = random_state,
    )

    # ── Paso 3: Preprocesar y dividir train/test ──────────────────────────────
    preprocess_task = preprocess_and_split(
        train_test_data     = extract_task.outputs["train_test_data"],
        target_col          = target_col,
        cat_cols_json       = cat_cols_json,
        test_fraction       = test_fraction,
        random_state        = random_state,
        feature_engineering = feature_engineering,
    )
    preprocess_task.set_cpu_limit("4").set_memory_limit("32G")

    # ── Paso 4: Entrenar LightGBM (Estrategia B) ──────────────────────────────
    train_task = train_lightgbm(
        train_data              = preprocess_task.outputs["train_data"],
        target_col              = target_col,
        n_estimators            = n_estimators,
        learning_rate           = learning_rate,
        num_leaves              = num_leaves,
        random_state            = random_state,
        hp_strategy             = hp_strategy,
        model_display_name      = model_display_name,
        project_id              = project_id,
        region                  = region,
        config_json             = config_json,
    )
    train_task.set_cpu_limit("8").set_memory_limit("32G")

    # ── Paso 5: Evaluar ───────────────────────────────────────────────────────
    eval_task = evaluate_model(
        test_data         = preprocess_task.outputs["test_data"],
        model_artifact    = train_task.outputs["model_artifact"],
        target_col        = target_col,
        min_auc_threshold = min_auc_threshold,
    )

    # ── Paso 6: Registrar en Model Registry ──────────────────────────────────
    register_task = register_model_to_registry(
        model_artifact          = train_task.outputs["model_artifact"],
        preprocessor_artifact   = preprocess_task.outputs["preprocessor_artifact"],
        metrics                 = eval_task.outputs["metrics"],
        project_id              = project_id,
        region                  = region,
        model_display_name      = model_display_name,
        serving_container_image = serving_container,
        min_auc_threshold       = min_auc_threshold,
        auto_promote            = auto_promote,
    )
    register_task.after(eval_task)
    register_task.after(ref_task)

    # ── Paso 7: Registrar el experimento en BigQuery (training_runs) ─────────
    log_training_run(
        model_artifact      = train_task.outputs["model_artifact"],
        metrics             = eval_task.outputs["metrics"],
        registered_model    = register_task.output,
        project_id          = project_id,
        model_name          = dataset_name,
        feature_engineering = feature_engineering,
        hp_strategy         = hp_strategy,
        train_window_rows   = train_window_rows,
        train_offset_rows   = extract_task.outputs["Output"],
        pipeline_job        = dsl.PIPELINE_JOB_NAME_PLACEHOLDER,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pipeline_root(project_id: str, cfg: DatasetPipelineConfig, env: str) -> str:
    # Reuses the model-artifacts bucket (provisioned in 00_base). The API and the
    # inbound inference job resolve the champion under the same root, so all three
    # agree on where artifacts and pipeline templates live.
    return f"gs://{project_id}-model-artifacts-bucket-{env}/vertex_pipelines"


def _build_parameter_values(
    project_id: str,
    region: str,
    cfg: DatasetPipelineConfig,
    env: str,
) -> dict:
    """Extrae del config todos los valores que el pipeline necesita para orquestar."""
    pipeline_root     = _pipeline_root(project_id, cfg, env)
    reference_gcs_uri = f"{pipeline_root}/{cfg.name}/reference_sample.parquet"
    # El watermark vive bajo el mismo pipeline_root (model-artifacts-bucket), que
    # comparten monitoring, training y la API.
    window_watermark  = (
        f"{pipeline_root}/{cfg.name}/monitoring_watermark.json"
    )
    hp_strategy = cfg.hp_strategy or (
        "inherit" if cfg.inherit_champion_params else "search"
    )
    lgbm = cfg.lgbm
    return {
        "project_id":              project_id,
        "region":                  region,
        "pipeline_root":           pipeline_root,
        "config_json":             cfg.to_json(),
        "dataset_name":            cfg.name,
        "bq_dataset":              cfg.bq_dataset,
        "bq_table":                cfg.bq_table,
        "target_col":              cfg.target_col,
        "cat_cols_json":           json.dumps(cfg.cat_cols),
        "sim_fraction":            cfg.sim_fraction,
        "test_fraction":           cfg.test_fraction,
        "random_state":            cfg.random_state,
        "model_display_name":      cfg.model_display_name,
        "min_auc_threshold":       cfg.min_auc_threshold,
        "serving_container":       cfg.serving_container,
        "n_estimators":             lgbm.n_estimators,
        "learning_rate":            lgbm.learning_rate,
        "num_leaves":               lgbm.num_leaves,
        "hp_strategy":              hp_strategy,
        "feature_engineering":      cfg.feature_engineering,
        "train_window_rows":        cfg.train_window_rows,
        "window_watermark_gcs_uri": window_watermark,
        "reference_gcs_uri":        reference_gcs_uri,
        "train_window_mode":        cfg.train_window_mode,
        "train_window_fraction":    cfg.train_window_fraction,
        "auto_promote":             False,  # CLI: challenger (el 1º se auto-promueve)
    }


def compile_training_pipeline(output_path: str = "training_pipeline.yaml") -> None:
    kfp.compiler.Compiler().compile(
        pipeline_func=training_pipeline,
        package_path=output_path,
    )
    print(f"Training pipeline compilado -> {output_path}")


def run_training_pipeline(
    project_id: str,
    region: str,
    cfg: DatasetPipelineConfig,
    env: str = "dev",
    service_account: str | None = None,
    wait: bool = False,
):
    pipeline_root = _pipeline_root(project_id, cfg, env)
    # staging_bucket explícito: sin él, Vertex crea un bucket cloud-ai-platform-* propio.
    aiplatform.init(project=project_id, location=region, staging_bucket=pipeline_root)
    compile_training_pipeline()

    # Subir el YAML compilado a GCS: es el template que usa la API
    # (POST /projects/{id}/retrain) para relanzar el entrenamiento.
    from google.cloud import storage
    bkt_name, prefix = pipeline_root.replace("gs://", "").split("/", 1)
    storage.Client(project=project_id).bucket(bkt_name).blob(
        f"{prefix}/{cfg.name}/training_pipeline.yaml"
    ).upload_from_filename("training_pipeline.yaml")
    print(f"Template subido -> {pipeline_root}/{cfg.name}/training_pipeline.yaml")

    job = aiplatform.PipelineJob(
        display_name     = f"{cfg.name}-training-{datetime.now().strftime('%Y%m%d-%H%M')}",
        template_path    = "training_pipeline.yaml",
        pipeline_root    = pipeline_root,
        parameter_values = _build_parameter_values(project_id, region, cfg, env),
        enable_caching   = True,
    )
    submit_kwargs = {"service_account": service_account} if service_account else {}
    job.submit(**submit_kwargs)
    print(f"Training pipeline lanzado: {job.resource_name}")
    print(f"Dataset: {cfg.name}  ({cfg.bq_dataset}.{cfg.bq_table})")
    print(f"Consola: https://console.cloud.google.com/vertex-ai/pipelines?project={project_id}")

    if wait:
        print("Esperando a que el pipeline complete (esto puede tardar varios minutos)...")
        job.wait()
        print(f"Pipeline finalizado con estado: {job.state}")
    return job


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
    parser.add_argument("--compile-only", action="store_true")
    parser.add_argument("--service-account", default=None,
                        help="SA to run the PipelineJob as (defaults to the Vertex/compute SA).")
    parser.add_argument("--wait", action="store_true",
                        help="Block until the pipeline finishes (used by deploy.sh).")
    args = parser.parse_args()

    cfg = CONFIGS[args.dataset]

    if args.compile_only:
        compile_training_pipeline()
    else:
        run_training_pipeline(
            args.project, args.region, cfg, args.env,
            service_account=args.service_account, wait=args.wait,
        )
