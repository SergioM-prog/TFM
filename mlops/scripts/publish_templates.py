"""
Compila y publica en GCS los templates de los pipelines (training + monitoring)
para TODOS los datasets, SIN entrenar. Deja el sistema listo tras un deploy:
la API (POST /projects/{id}/retrain) y la monitorización encuentran su YAML en
gs://.../vertex_pipelines/{dataset}/.

El YAML compilado es agnóstico del dataset (el dataset va en los
parameter_values al lanzar, no dentro del template), así que se compila una vez
y se sube a la carpeta de cada dataset. Reutiliza compile_* y _pipeline_root de
los propios pipelines para que las rutas no se desincronicen de lo que espera la
API.

Uso:
  python -m mlops.scripts.publish_templates --project <id> --env dev
"""
from __future__ import annotations

import argparse

from google.cloud import storage

from mlops.config.dataset_configs import CONFIGS
from mlops.pipelines.training_pipeline import compile_training_pipeline, _pipeline_root
from mlops.pipelines.monitoring_pipeline import compile_monitoring_pipeline

TRAINING_YAML = "training_pipeline.yaml"
MONITORING_YAML = "monitoring_pipeline.yaml"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--env", default="dev", choices=["dev", "prod"])
    args = parser.parse_args()

    # Compila una sola vez (agnóstico del dataset).
    compile_training_pipeline(TRAINING_YAML)
    compile_monitoring_pipeline(MONITORING_YAML)

    # _pipeline_root no usa el cfg; cualquiera sirve para resolver bucket/prefix.
    any_cfg = next(iter(CONFIGS.values()))
    root = _pipeline_root(args.project, any_cfg, args.env)  # gs://bucket/vertex_pipelines
    bucket_name, prefix = root.replace("gs://", "").split("/", 1)
    bucket = storage.Client(project=args.project).bucket(bucket_name)

    for cfg in CONFIGS.values():
        # La API busca el training en {cfg.name}/training_pipeline.yaml y la
        # monitorización en {cfg.name}/compiled_pipeline.yaml.
        bucket.blob(f"{prefix}/{cfg.name}/{TRAINING_YAML}").upload_from_filename(TRAINING_YAML)
        bucket.blob(f"{prefix}/{cfg.name}/compiled_pipeline.yaml").upload_from_filename(MONITORING_YAML)
        print(f"  {cfg.name}: templates subidos -> gs://{bucket_name}/{prefix}/{cfg.name}/")

    print(f"Publicados templates de training+monitoring para {len(CONFIGS)} datasets.")


if __name__ == "__main__":
    main()
