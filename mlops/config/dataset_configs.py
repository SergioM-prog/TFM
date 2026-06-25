"""
Configuraciones modulares por dataset para los pipelines de entrenamiento y monitorización.

Para entrenar sobre un dataset distinto solo hay que instanciar una config diferente
y pasarla a run_training_pipeline() o run_monitoring_pipeline() — el código del
pipeline no cambia.

Configs disponibles:
  IMPAGO_CREDITO   → raw_credit_data / df_modelado  (este TFM)
  TELCO_CHURN      → raw_telco_data  / df_modelado_telco
  PAYSIM_FRAUD     → raw_paysim_data / df_modelado_paysim
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import List


# ── Hiperparámetros LightGBM ──────────────────────────────────────────────────

@dataclass
class LGBMParams:
    n_estimators: int    = 1000
    learning_rate: float = 0.05
    num_leaves: int      = 63
    min_child_samples: int = 50
    subsample: float     = 0.8
    colsample_bytree: float = 0.8


# ── Umbrales de detección de drift ────────────────────────────────────────────

@dataclass
class DriftConfig:
    # Fracción mínima de features que deben derivar para lanzar reentrenamiento
    drift_share_threshold: float = 0.30
    # Test estadístico para variables continuas (ks = Kolmogorov-Smirnov)
    stattest: str                = "ks"
    stattest_threshold: float    = 0.05
    # Test estadístico para variables categóricas
    cat_stattest: str            = "chi2_test"
    cat_stattest_threshold: float = 0.05
    # Nº mínimo de filas nuevas para que tenga sentido ejecutar el análisis
    min_new_rows: int            = 5_000
    # Nº de filas por batch en cada ejecución del pipeline de monitorización
    monitoring_batch_size: int   = 50_000


# ── Configuración completa de un dataset/pipeline ────────────────────────────

@dataclass
class DatasetPipelineConfig:
    # Identificador único (usado como prefijo en GCS y nombres de jobs)
    name: str

    # BigQuery — tabla dbt lista para modelado
    bq_dataset: str
    bq_table: str

    # Variable objetivo
    target_col: str

    # Columnas categóricas (el resto se trata como numéricas)
    cat_cols: List[str]

    # Nombre del modelo en Vertex AI Model Registry
    model_display_name: str

    # ── Partición ─────────────────────────────────────────────────────────────
    sim_fraction: float  = 0.20    # reservado para simulación/monitorización
    test_fraction: float = 0.125   # del 80% restante → 10% del total
    random_state: int    = 42

    # ── Quality gate para registrar el modelo ─────────────────────────────────
    min_auc_threshold: float = 0.65

    # ── Hiperparámetros ───────────────────────────────────────────────────────
    lgbm: LGBMParams   = field(default_factory=LGBMParams)

    # ── Drift detection ───────────────────────────────────────────────────────
    drift: DriftConfig = field(default_factory=DriftConfig)

    # ── Serving container de Vertex AI ────────────────────────────────────────
    serving_container: str = (
        "us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-3:latest"
    )

    # ── Recursos de entrenamiento ─────────────────────────────────────────────
    train_machine_type: str    = "n1-standard-8"
    train_accelerator: str     = "NVIDIA_TESLA_T4"
    train_accelerator_count: int = 1

    # ── Serialización (para pasar la config como string a los pipelines KFP) ──

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, json_str: str) -> DatasetPipelineConfig:
        d = json.loads(json_str)
        d["lgbm"]  = LGBMParams(**d["lgbm"])
        d["drift"] = DriftConfig(**d["drift"])
        return cls(**d)


# =============================================================================
# Configs predefinidas
# =============================================================================

IMPAGO_CREDITO = DatasetPipelineConfig(
    name               = "impago_credito",
    bq_dataset         = "impago_credito_ml",
    bq_table           = "df_modelado",
    target_col         = "es_default",
    model_display_name = "impago-credito-lgbm",
    cat_cols = [
        "finalidad_prestamo",
        "estado_verificacion_ingresos",
        "tipo_solicitud",
        "grado_riesgo",
        "tipo_vivienda",
    ],
    min_auc_threshold = 0.65,
    lgbm  = LGBMParams(n_estimators=1000, learning_rate=0.05, num_leaves=63),
    drift = DriftConfig(drift_share_threshold=0.30, min_new_rows=5_000),
)

TELCO_CHURN = DatasetPipelineConfig(
    name               = "telco_churn",
    bq_dataset         = "telco_ml",
    bq_table           = "df_modelado_telco",
    target_col         = "churn",
    model_display_name = "telco-churn-lgbm",
    cat_cols = [
        "gender", "InternetService", "Contract",
        "PaymentMethod", "MultipleLines",
    ],
    min_auc_threshold = 0.70,
    lgbm  = LGBMParams(n_estimators=500, learning_rate=0.05, num_leaves=31),
    drift = DriftConfig(drift_share_threshold=0.25, min_new_rows=1_000),
)

PAYSIM_FRAUD = DatasetPipelineConfig(
    name               = "paysim_fraud",
    bq_dataset         = "paysim_ml",
    bq_table           = "df_modelado_paysim",
    target_col         = "isFraud",
    model_display_name = "paysim-fraud-lgbm",
    cat_cols           = ["type"],
    min_auc_threshold  = 0.90,
    lgbm  = LGBMParams(n_estimators=1000, learning_rate=0.03, num_leaves=127),
    drift = DriftConfig(drift_share_threshold=0.20, min_new_rows=10_000),
)

# Mapa global: acceso por nombre desde CLI o Cloud Scheduler
CONFIGS: dict[str, DatasetPipelineConfig] = {
    "impago_credito": IMPAGO_CREDITO,
    "telco_churn":    TELCO_CHURN,
    "paysim_fraud":   PAYSIM_FRAUD,
}
