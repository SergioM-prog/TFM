from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Values from int_credit__loans_enriched.sql (compared after lower())
_IMPAGO_VALUES = frozenset({
    "incobrable",
    "retraso de 31 a 120 días",
    "retraso de 16 a 30 días",
    "default",
})
_NO_IMPAGO_VALUES = frozenset({
    "pagado completamente",
    "al corriente",
    "periodo de gracia",
})

_TRUE_VALS = frozenset({"y", "yes", "s", "si", "sí", "1", "true", "t"})
_FALSE_VALS = frozenset({"n", "no", "0", "false", "f"})

_FLOAT_COLS = [
    "puntuacion_crediticia_min", "puntuacion_crediticia_max", "puntuacion_crediticia_media",
    "importe_solicitado", "importe_financiado", "importe_no_financiado",
    "ratio_financiacion", "ratio_prestamo_ingresos", "ingresos_anuales", "cuota_mensual",
    "saldo_credito_revolving", "capital_pendiente", "total_pagado", "capital_pagado",
    "intereses_pagados", "importe_ultimo_pago",
]
_PCT_COLS = ["tipo_interes", "porcentaje_uso_credito_revolving"]
_INT_COLS = [
    "impago_ultimos_2_anios", "consultas_credito_ultimos_6_meses",
    "lineas_credito_abiertas", "registros_publicos_negativos", "total_lineas_credito",
    "cuentas_hipotecarias", "bancarrotas_publicas",
]
_DATE_COLS = [
    "fecha_emision", "fecha_primera_linea_credito", "fecha_ultimo_pago", "fecha_proximo_pago",
]
_CAT_COLS = [
    "finalidad_prestamo", "estado_prestamo", "estado_verificacion_ingresos",
    "tipo_solicitud", "grado_riesgo", "tipo_vivienda",
]


def _nullify(s: pd.Series) -> pd.Series:
    return s.str.strip().replace("", None)


def _yn_to_bool(s: pd.Series) -> pd.arrays.BooleanArray:
    lower = s.fillna("").str.strip().str.lower()
    return pd.array(
        np.select(
            [lower.isin(_TRUE_VALS), lower.isin(_FALSE_VALS)],
            [True, False],
            default=pd.NA,
        ),
        dtype="boolean",
    )


def transform_credit(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for col in _FLOAT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(_nullify(df[col]), errors="coerce")

    for col in _PCT_COLS:
        if col in df.columns:
            cleaned = _nullify(df[col]).str.replace("%", "", regex=False)
            df[col] = pd.to_numeric(cleaned, errors="coerce") / 100.0

    # "36 meses" → 36
    if "plazo_prestamo" in df.columns:
        df["plazo_prestamo"] = pd.to_numeric(
            df["plazo_prestamo"].str.extract(r"(\d+)", expand=False),
            errors="coerce",
        ).astype("Int64")

    # "< 1 año" → 0, "10+ años" → 10, "5 años" → 5
    if "antiguedad_laboral" in df.columns:
        raw = df["antiguedad_laboral"].fillna("").str.strip()
        lt1_mask = raw.str.contains(r"<\s*1", na=False)
        nums = pd.to_numeric(raw.str.extract(r"(\d+)", expand=False), errors="coerce").astype("Int64")
        nums[lt1_mask] = 0
        df["antiguedad_laboral"] = nums

    for col in _INT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(_nullify(df[col]), errors="coerce").astype("Int64")

    for col in _DATE_COLS:
        if col in df.columns:
            df[col] = pd.to_datetime(
                _nullify(df[col]), format="%d/%m/%Y", errors="coerce"
            )

    if "plan_pagos_activo" in df.columns:
        df["plan_pagos_activo"] = _yn_to_bool(df["plan_pagos_activo"])

    for col in _CAT_COLS:
        if col in df.columns:
            df[col] = _nullify(df[col])

    if "estado_prestamo" in df.columns:
        lower_estado = df["estado_prestamo"].str.lower().fillna("")
        df["es_impago"] = pd.array(
            np.select(
                [lower_estado.isin(_IMPAGO_VALUES), lower_estado.isin(_NO_IMPAGO_VALUES)],
                [True, False],
                default=pd.NA,
            ),
            dtype="boolean",
        )

    return df
