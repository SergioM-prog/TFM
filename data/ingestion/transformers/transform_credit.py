from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Replicates the credit modelling transformation used to train the model
# (see data/exploration/credit/eda_credit.ipynb → df_modelado_cr.csv).
# Output is the model-ready dataset: cleaning + feature engineering + target.
# The scaling/encoding lives inside the model pipeline (StandardScaler /
# OrdinalEncoder) and is intentionally NOT applied here.

# Row index from which the source rows are synthetic (SMOTE oversampling).
_SYNTHETIC_START_INDEX = 2_029_952

# estado_prestamo values that define the positive class es_default = 1.
_DEFAULT_STATES = frozenset({
    "Incobrable",
    "Default",
    "Retraso de 31 a 120 días",
})

# "< 1 año" → 0, "10+ años" → 10, "N años" → N.
_ANTIGUEDAD_MAP = {
    "< 1 año": 0, "1 año": 1, "2 años": 2, "3 años": 3, "4 años": 4,
    "5 años": 5, "6 años": 6, "7 años": 7, "8 años": 8, "9 años": 9,
    "10+ años": 10,
}

# Final model-ready columns (order matches the BigQuery table schema).
_NUMERIC_OUTPUT = [
    "puntuacion_crediticia_min", "puntuacion_crediticia_max", "puntuacion_crediticia_media",
    "importe_solicitado", "importe_financiado", "importe_no_financiado", "ratio_financiacion",
    "ratio_prestamo_ingresos", "tipo_interes", "plazo_prestamo", "ingresos_anuales",
    "cuota_mensual", "impago_ultimos_2_anios", "consultas_credito_ultimos_6_meses",
    "lineas_credito_abiertas", "registros_publicos_negativos", "saldo_credito_revolving",
    "porcentaje_uso_credito_revolving", "total_lineas_credito", "cuentas_hipotecarias",
    "bancarrotas_publicas", "antiguedad_laboral_num", "es_sintetico",
    "anios_historial_credito", "cuota_ingreso_ratio", "saldo_revolving_ingresos_ratio",
    "utilizacion_lineas_ratio", "lineas_inactivas",
]
_CATEGORICAL_OUTPUT = [
    "finalidad_prestamo", "estado_verificacion_ingresos", "tipo_solicitud",
    "grado_riesgo", "tipo_vivienda",
]
TARGET = "es_default"
OUTPUT_COLUMNS = _NUMERIC_OUTPUT + _CATEGORICAL_OUTPUT + [TARGET]


def _strip_pct(s: pd.Series) -> pd.Series:
    return pd.to_numeric(
        s.astype("string").str.replace("%", "", regex=False).str.strip(),
        errors="coerce",
    )


def transform_credit(df: pd.DataFrame, for_inference: bool = False) -> pd.DataFrame:
    """Apply the credit model-ready transformation.

    When ``for_inference`` is True the data comes from a frontend upload for
    batch inference: it arrives without the target (and therefore without the
    ``estado_prestamo`` column it is derived from), so the target step is
    skipped and ``es_default`` is dropped from the output.
    """
    df = df.copy()

    # --- 1. Numeric parsing of text columns ---
    # No /100 scaling: training keeps tipo_interes and
    # porcentaje_uso_credito_revolving as plain percentage numbers (e.g. 7.97).
    df["tipo_interes"] = _strip_pct(df["tipo_interes"])
    df["porcentaje_uso_credito_revolving"] = _strip_pct(df["porcentaje_uso_credito_revolving"])
    df["plazo_prestamo"] = pd.to_numeric(
        df["plazo_prestamo"].astype("string").str.extract(r"(\d+)", expand=False),
        errors="coerce",
    ).astype("Int64")
    df["antiguedad_laboral_num"] = df["antiguedad_laboral"].map(_ANTIGUEDAD_MAP)

    # --- 2. Dates (feed the credit-history feature) ---
    for col in ["fecha_emision", "fecha_primera_linea_credito"]:
        df[col] = pd.to_datetime(df[col], format="%d/%m/%Y", errors="coerce")

    # --- 3. Global median imputation (matches the training notebook) ---
    df["ingresos_anuales"] = df["ingresos_anuales"].fillna(df["ingresos_anuales"].median())
    df["antiguedad_laboral_num"] = df["antiguedad_laboral_num"].fillna(
        df["antiguedad_laboral_num"].median()
    )
    df["porcentaje_uso_credito_revolving"] = df["porcentaje_uso_credito_revolving"].fillna(
        df["porcentaje_uso_credito_revolving"].median()
    )

    # --- 4. Income outlier fix: < 100 → median of valid incomes; recompute ratio ---
    median_valid_income = df.loc[df["ingresos_anuales"] >= 100, "ingresos_anuales"].median()
    df.loc[df["ingresos_anuales"] < 100, "ingresos_anuales"] = median_valid_income
    df["ratio_prestamo_ingresos"] = df["importe_solicitado"] / df["ingresos_anuales"]

    # --- 5. Synthetic-data flag (by original row order) ---
    df["es_sintetico"] = (np.arange(len(df)) >= _SYNTHETIC_START_INDEX).astype(int)

    # --- 6. Binary target from estado_prestamo (skipped for inference) ---
    if not for_inference:
        df["es_default"] = df["estado_prestamo"].isin(_DEFAULT_STATES).astype(int)

    # --- 7. Feature engineering ---
    df["anios_historial_credito"] = (
        (df["fecha_emision"] - df["fecha_primera_linea_credito"]).dt.days / 365.25
    ).clip(lower=0)
    df["cuota_ingreso_ratio"] = (df["cuota_mensual"] * 12) / df["ingresos_anuales"]
    df["saldo_revolving_ingresos_ratio"] = df["saldo_credito_revolving"] / df["ingresos_anuales"]
    df["utilizacion_lineas_ratio"] = (
        df["lineas_credito_abiertas"] / df["total_lineas_credito"].replace(0, np.nan)
    ).fillna(0)
    df["lineas_inactivas"] = (
        df["total_lineas_credito"] - df["lineas_credito_abiertas"]
    ).clip(lower=0)

    output_columns = _NUMERIC_OUTPUT + _CATEGORICAL_OUTPUT
    if not for_inference:
        output_columns = output_columns + [TARGET]
    result = df.reindex(columns=output_columns)
    logger.info(
        "Transformed %d credit rows → %d model-ready columns%s",
        len(result), result.shape[1], " (no target, inference)" if for_inference else "",
    )
    return result
