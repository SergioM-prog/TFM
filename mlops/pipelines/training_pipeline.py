"""
Pipeline de entrenamiento/reentrenamiento en Vertex AI Pipelines.

Flujo:
  BigQuery (dbt) → extract → save_reference → preprocess+split
                → train → evaluate → [register]

El pipeline es agnóstico al dataset: todos los parámetros específicos
viajan en config_json (DatasetPipelineConfig.to_json()).
Para entrenar sobre un dataset distinto, pasa una config diferente.

Lanzamiento:
  python pipeline.py --project <id> --region europe-west1 --dataset impago_credito --env dev
  python pipeline.py --project <id> --region europe-west1 --dataset telco_churn --env prod
"""
import argparse
import json
from datetime import datetime

import kfp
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
)


@pipeline(
    name="impago-credito-training",
    description="Entrena y registra un modelo de clasificación desde BigQuery (config-driven)",
)
def training_pipeline(
    project_id: str,
    region: str,
    pipeline_root: str,
    config_json: str,    # DatasetPipelineConfig.to_json() — toda la config viaja aquí
):
    import json as _json
    cfg = _json.loads(config_json)

    gcs_base          = f"{pipeline_root}/{cfg['name']}"
    reference_gcs_uri = f"{gcs_base}/reference_sample.parquet"

    # ── Paso 1: Extraer datos desde BigQuery ──────────────────────────────────
    extract_task = extract_from_bigquery(
        project_id  = project_id,
        bq_dataset  = cfg["bq_dataset"],
        bq_table    = cfg["bq_table"],
        target_col  = cfg["target_col"],
        sim_fraction = cfg["sim_fraction"],
        random_state = cfg["random_state"],
    )

    # ── Paso 2: Guardar muestra de referencia para monitorización ─────────────
    # Corre en paralelo con preprocess (no depende de él)
    ref_task = save_reference_sample(
        train_test_data   = extract_task.outputs["train_test_data"],
        project_id        = project_id,
        reference_gcs_uri = reference_gcs_uri,
        sample_size       = 20_000,
        random_state      = cfg["random_state"],
    )

    # ── Paso 3: Preprocesar y dividir train/test ──────────────────────────────
    preprocess_task = preprocess_and_split(
        train_test_data = extract_task.outputs["train_test_data"],
        target_col      = cfg["target_col"],
        test_fraction   = cfg["test_fraction"],
        random_state    = cfg["random_state"],
    )

    # ── Paso 4: Entrenar LightGBM (Estrategia B) ─────────────────────────────
    # inherit_champion_params=True  → hereda params del champion (drift, urgente)
    # inherit_champion_params=False → búsqueda Optuna completa (retrain periódico)
    lgbm = cfg["lgbm"]
    train_task = train_lightgbm(
        train_data              = preprocess_task.outputs["train_data"],
        target_col              = cfg["target_col"],
        n_estimators            = lgbm["n_estimators"],
        learning_rate           = lgbm["learning_rate"],
        num_leaves              = lgbm["num_leaves"],
        random_state            = cfg["random_state"],
        inherit_champion_params = cfg.get("inherit_champion_params", True),
        model_display_name      = cfg["model_display_name"],
        project_id              = project_id,
        region                  = region,
        config_json             = config_json,
    )
    train_task.set_accelerator_type(cfg["train_accelerator"]).set_accelerator_limit(
        cfg["train_accelerator_count"]
    )
    train_task.set_machine_type(cfg["train_machine_type"])

    # ── Paso 5: Evaluar ───────────────────────────────────────────────────────
    eval_task = evaluate_model(
        test_data         = preprocess_task.outputs["test_data"],
        model_artifact    = train_task.outputs["model_artifact"],
        target_col        = cfg["target_col"],
        min_auc_threshold = cfg["min_auc_threshold"],
    )

    # ── Paso 6: Registrar en Model Registry (si supera el umbral de AUC) ──────
    register_task = register_model_to_registry(
        model_artifact         = train_task.outputs["model_artifact"],
        preprocessor_artifact  = preprocess_task.outputs["preprocessor_artifact"],
        metrics                = eval_task.outputs["metrics"],
        project_id             = project_id,
        region                 = region,
        model_display_name     = cfg["model_display_name"],
        serving_container_image = cfg["serving_container"],
        min_auc_threshold      = cfg["min_auc_threshold"],
    )
    register_task.after(eval_task)
    register_task.after(ref_task)   # asegura que la referencia ya está guardada


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pipeline_root(project_id: str, cfg: DatasetPipelineConfig, env: str) -> str:
    return f"gs://{project_id}-tfm-iadata-data-{env}/vertex_pipelines"


def compile_training_pipeline(output_path: str = "training_pipeline.yaml") -> None:
    kfp.compiler.Compiler().compile(
        pipeline_func=training_pipeline,
        package_path=output_path,
    )
    print(f"Training pipeline compilado → {output_path}")


def run_training_pipeline(
    project_id: str,
    region: str,
    cfg: DatasetPipelineConfig,
    env: str = "dev",
) -> None:
    pipeline_root = _pipeline_root(project_id, cfg, env)
    aiplatform.init(project=project_id, location=region)
    compile_training_pipeline()

    job = aiplatform.PipelineJob(
        display_name   = f"{cfg.name}-training-{datetime.now().strftime('%Y%m%d-%H%M')}",
        template_path  = "training_pipeline.yaml",
        pipeline_root  = pipeline_root,
        parameter_values = {
            "project_id":    project_id,
            "region":        region,
            "pipeline_root": pipeline_root,
            "config_json":   cfg.to_json(),
        },
        enable_caching = True,
    )
    job.submit()
    print(f"Training pipeline lanzado: {job.resource_name}")
    print(f"Dataset:  {cfg.name}  ({cfg.bq_dataset}.{cfg.bq_table})")
    print(f"Ver en consola: https://console.cloud.google.com/vertex-ai/pipelines?project={project_id}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project",  required=True)
    parser.add_argument("--region",   default="europe-west1")
    parser.add_argument("--env",      default="dev", choices=["dev", "prod"])
    parser.add_argument(
        "--dataset",
        default="impago_credito",
        choices=list(CONFIGS.keys()),
        help="Nombre del dataset a entrenar (definido en config.py)",
    )
    parser.add_argument("--compile-only", action="store_true")
    args = parser.parse_args()

    cfg = CONFIGS[args.dataset]

    if args.compile_only:
        compile_training_pipeline()
    else:
        run_training_pipeline(args.project, args.region, cfg, args.env)
