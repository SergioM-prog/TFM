"""
Simula la llegada progresiva de datos de producción con drift creciente,
ejecutando el monitoring pipeline varias veces por dataset con severidades
incrementales. Cada ejecución:

  - avanza el watermark (llegan datos nuevos),
  - perturba el batch según la severidad (data drift en ml_monitoring.data_drift),
  - evalúa el champion sobre el batch (concept drift en ml_monitoring.model_performance).

Las ejecuciones de un mismo dataset son secuenciales (comparten watermark);
los datasets distintos pueden lanzarse en paralelo (procesos separados).

Uso:
  python -m mlops.scripts.simulate_drift --dataset impago_credito
  python -m mlops.scripts.simulate_drift --dataset telco_churn --severities 0,1,2
  python -m mlops.scripts.simulate_drift --dataset all
"""
from __future__ import annotations

import argparse

from mlops.config.dataset_configs import CONFIGS
from mlops.pipelines.monitoring_pipeline import run_monitoring_pipeline

DEFAULT_SEVERITIES = [0.0, 0.8, 1.6, 2.5]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="tfm-ms-497614")
    parser.add_argument("--region",  default="europe-west1")
    parser.add_argument("--env",     default="dev", choices=["dev", "prod"])
    parser.add_argument("--dataset", required=True,
                        choices=[*CONFIGS.keys(), "all"])
    parser.add_argument("--severities", default=None,
                        help="Lista separada por comas, ej: 0,0.8,1.6,2.5")
    args = parser.parse_args()

    severities = (
        [float(s) for s in args.severities.split(",")]
        if args.severities else DEFAULT_SEVERITIES
    )
    datasets = list(CONFIGS.keys()) if args.dataset == "all" else [args.dataset]

    for name in datasets:
        cfg = CONFIGS[name]
        for i, sev in enumerate(severities, 1):
            print(f"\n=== {name} [{i}/{len(severities)}] :: severidad {sev} ===")
            run_monitoring_pipeline(
                project_id     = args.project,
                region         = args.region,
                cfg            = cfg,
                env            = args.env,
                drift_severity = sev,
                wait           = True,   # secuencial: comparten watermark
            )


if __name__ == "__main__":
    main()
