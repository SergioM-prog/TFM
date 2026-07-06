"""
Lanza una batería de entrenamientos por dataset con distintos hiperparámetros
y variantes de feature engineering, para poblar el Model Registry y la tabla
ml_monitoring.training_runs con experimentos comparables.

Uso:
  python -m mlops.scripts.run_experiments --project tfm-ms-497614 --dataset all
  python -m mlops.scripts.run_experiments --dataset telco_churn
"""
from __future__ import annotations

import argparse
from dataclasses import replace

from mlops.config.dataset_configs import CONFIGS, LGBMParams
from mlops.pipelines.training_pipeline import run_training_pipeline

# Variantes por dataset: (feature_engineering, hp_strategy, LGBMParams)
# "fixed" usa los params tal cual; "search" lanza Optuna sobre HPSearchSpace.
VARIANTS: dict[str, list[tuple[str, str, LGBMParams]]] = {
    "impago_credito": [
        ("baseline",   "fixed", LGBMParams(n_estimators=400,  learning_rate=0.10, num_leaves=31)),
        ("scaled",     "fixed", LGBMParams(n_estimators=800,  learning_rate=0.03, num_leaves=127)),
        ("log_scaled", "fixed", LGBMParams(n_estimators=1000, learning_rate=0.05, num_leaves=63)),
    ],
    "telco_churn": [
        ("baseline",   "search", LGBMParams(n_estimators=500, learning_rate=0.05, num_leaves=31)),
        ("scaled",     "fixed",  LGBMParams(n_estimators=300, learning_rate=0.10, num_leaves=15)),
        ("log_scaled", "fixed",  LGBMParams(n_estimators=800, learning_rate=0.03, num_leaves=63)),
    ],
    "paysim_fraud": [
        ("baseline",   "fixed", LGBMParams(n_estimators=600,  learning_rate=0.05, num_leaves=63)),
        ("scaled",     "fixed", LGBMParams(n_estimators=1000, learning_rate=0.03, num_leaves=127)),
        ("log_scaled", "fixed", LGBMParams(n_estimators=400,  learning_rate=0.10, num_leaves=31)),
    ],
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="tfm-ms-497614")
    parser.add_argument("--region",  default="europe-west1")
    parser.add_argument("--env",     default="dev", choices=["dev", "prod"])
    parser.add_argument("--dataset", default="all",
                        choices=["all", *CONFIGS.keys()])
    parser.add_argument("--service-account", default=None)
    args = parser.parse_args()

    datasets = list(CONFIGS) if args.dataset == "all" else [args.dataset]
    for ds in datasets:
        base = CONFIGS[ds]
        for fe, strategy, params in VARIANTS[ds]:
            cfg = replace(base, feature_engineering=fe, hp_strategy=strategy, lgbm=params)
            print(f"\n=== {ds} :: fe={fe} hp={strategy} "
                  f"(ne={params.n_estimators}, lr={params.learning_rate}, "
                  f"leaves={params.num_leaves}) ===")
            run_training_pipeline(
                args.project, args.region, cfg, args.env,
                service_account=args.service_account,
            )


if __name__ == "__main__":
    main()
