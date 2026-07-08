"""
Configuraciones modulares por dataset para los pipelines de entrenamiento y monitorización.

Para entrenar sobre un dataset distinto solo hay que instanciar una config diferente
y pasarla a run_training_pipeline() o run_monitoring_pipeline() — el código del
pipeline no cambia.

Configs disponibles (bq_dataset.bq_table = tabla model-ready que carga el ETL):
  IMPAGO_CREDITO   → credit_data.loans              (este TFM)
  TELCO_CHURN      → telco_ml.df_modelado_telco     (pendiente de unificar a telco_data.telco_customers)
  PAYSIM_FRAUD     → paysim_ml.df_modelado_paysim   (pendiente de unificar a paysim_data.paysim_transactions)

Estrategia B de reentrenamiento (inherit_champion_params):
  True  → retrain urgente por drift: hereda params del champion en Model Registry
           (rápido, ~30 min, sin búsqueda)
  False → retrain periódico planificado: búsqueda Bayesiana completa con Optuna
           (lento, ~1-2 h, explora el espacio definido en HPSearchSpace)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import List


# ── Hiperparámetros LightGBM ──────────────────────────────────────────────────

@dataclass
class LGBMParams:
    n_estimators: int      = 1000
    learning_rate: float   = 0.05
    num_leaves: int        = 63
    min_child_samples: int = 50
    subsample: float       = 0.8
    colsample_bytree: float = 0.8


# ── Espacio de búsqueda para HP tuning periódico (Optuna TPE) ─────────────────

@dataclass
class HPSearchSpace:
    n_estimators_min: int      = 200
    n_estimators_max: int      = 1500
    learning_rate_min: float   = 0.01
    learning_rate_max: float   = 0.30
    num_leaves_min: int        = 20
    num_leaves_max: int        = 200
    min_child_samples_min: int = 20
    min_child_samples_max: int = 200
    # Nº de trials de Optuna; más trials = mejor resultado pero más tiempo
    n_trials: int              = 30


# ── Umbrales de detección de drift ────────────────────────────────────────────

@dataclass
class DriftConfig:
    # Fracción mínima de features que deben derivar para lanzar reentrenamiento
    drift_share_threshold: float = 0.30
    # Test estadístico de drift. PSI (Population Stability Index) para numéricas y
    # categóricas: interpretable y con bandas estándar (PSI<0.1 ok, 0.1-0.25 warning,
    # >0.25 alerta), alineado con la visualización del frontend.
    stattest: str                = "psi"
    stattest_threshold: float    = 0.1
    cat_stattest: str            = "psi"
    cat_stattest_threshold: float = 0.1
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

    # ── Hiperparámetros (valores de referencia / fallback) ────────────────────
    lgbm: LGBMParams = field(default_factory=LGBMParams)

    # ── Estrategia B: resolución de hiperparámetros en cada retrain ───────────
    # True  → retrain urgente: hereda params del champion (drift detectado)
    # False → retrain periódico: búsqueda Bayesiana completa con Optuna
    inherit_champion_params: bool = True
    hp_search: HPSearchSpace = field(default_factory=HPSearchSpace)

    # Estrategia explícita: "inherit" | "search" | "fixed". Si queda vacía se
    # deriva de inherit_champion_params (compatibilidad). "fixed" usa los
    # LGBMParams de la config tal cual — útil para lanzar experimentos variados.
    hp_strategy: str = ""

    # ── Feature engineering aplicado en preprocess_and_split ─────────────────
    # "baseline" (OrdinalEncoder+imputers) | "scaled" (+StandardScaler)
    # | "log_scaled" (+arcsinh y StandardScaler)
    feature_engineering: str = "baseline"

    # ── Ventana móvil de entrenamiento ────────────────────────────────────────
    # 0 = tabla completa. >0 = entrenar solo con las `train_window_rows` filas
    # más recientes según el watermark de monitorización (entran X nuevas,
    # salen X viejas en cada retrain).
    train_window_rows: int = 0

    # ── Selección de datos de entrenamiento ───────────────────────────────────
    # "full"      → toda la tabla (por defecto)
    # "window"    → ventana móvil: últimas `train_window_rows` filas (watermark)
    # "first_pct" → primeras `train_window_fraction` (0-1) de la tabla, por orden
    # "last_pct"  → últimas `train_window_fraction` (0-1) de la tabla, por orden
    # (El orden es el de la tabla, no cronológico salvo que se ingeste por fecha.)
    train_window_mode: str = "full"
    train_window_fraction: float = 0.0

    # ── Drift detection ───────────────────────────────────────────────────────
    drift: DriftConfig = field(default_factory=DriftConfig)

    # ── Serving container de Vertex AI ────────────────────────────────────────
    serving_container: str = (
        "us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-3:latest"
    )

    # ── Recursos de entrenamiento ─────────────────────────────────────────────
    train_machine_type: str      = "n1-standard-8"
    train_accelerator: str       = "NVIDIA_TESLA_T4"
    train_accelerator_count: int = 1

    # ── Serialización (para pasar la config como string a los pipelines KFP) ──

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, json_str: str) -> DatasetPipelineConfig:
        d = json.loads(json_str)
        d["lgbm"]      = LGBMParams(**d["lgbm"])
        d["drift"]     = DriftConfig(**d["drift"])
        d["hp_search"] = HPSearchSpace(**d.get("hp_search", {}))
        return cls(**d)


# =============================================================================
# Configs predefinidas
# =============================================================================

IMPAGO_CREDITO = DatasetPipelineConfig(
    name               = "impago_credito",
    # Tabla model-ready (df_modelado), igual que telco/paysim leen su *_ml.
    # El ETL deja el crudo en credit_data.loans; la transformación produce este.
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
    min_auc_threshold       = 0.65,
    lgbm                    = LGBMParams(n_estimators=1000, learning_rate=0.05, num_leaves=63),
    inherit_champion_params = True,
    hp_search               = HPSearchSpace(n_trials=30),
    drift                   = DriftConfig(drift_share_threshold=0.30, min_new_rows=5_000),
    # ventana móvil: ~2M filas (la tabla tiene ~3.4M); cada retrain desliza
    # la ventana según los datos ya "llegados" (watermark de monitorización)
    train_window_rows       = 2_000_000,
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
    min_auc_threshold       = 0.70,
    lgbm                    = LGBMParams(n_estimators=500, learning_rate=0.05, num_leaves=31),
    inherit_champion_params = True,
    hp_search               = HPSearchSpace(
        n_estimators_max=800, num_leaves_max=100, n_trials=25
    ),
    # tabla de 7k filas: batches de 2k para poder ejecutar varias rondas de
    # monitorización antes de agotar la tabla
    drift = DriftConfig(drift_share_threshold=0.25, min_new_rows=1_000,
                        monitoring_batch_size=2_000),
    train_window_rows = 5_000,
)

PAYSIM_FRAUD = DatasetPipelineConfig(
    name               = "paysim_fraud",
    bq_dataset         = "paysim_ml",
    bq_table           = "df_modelado_paysim",
    target_col         = "isFraud",
    model_display_name = "paysim-fraud-lgbm",
    cat_cols           = ["type"],
    min_auc_threshold  = 0.90,
    lgbm               = LGBMParams(n_estimators=1000, learning_rate=0.03, num_leaves=127),
    inherit_champion_params = True,
    hp_search               = HPSearchSpace(
        num_leaves_min=64, num_leaves_max=300, n_trials=40
    ),
    drift = DriftConfig(drift_share_threshold=0.20, min_new_rows=10_000),
    train_window_rows = 300_000,
)

# Mapa global: acceso por nombre desde CLI o Cloud Scheduler
CONFIGS: dict[str, DatasetPipelineConfig] = {
    "impago_credito": IMPAGO_CREDITO,
    "telco_churn":    TELCO_CHURN,
    "paysim_fraud":   PAYSIM_FRAUD,
}
