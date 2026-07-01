from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Categorías de estado_prestamo ─────────────────────────────────────────────
# "Recién emitido" excluido: no tiene historial de pago → data leakage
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

_TRUE_VALS  = frozenset({"y", "yes", "s", "si", "sí", "1", "true", "t"})
_FALSE_VALS = frozenset({"n", "no", "0", "false", "f"})

_FLOAT_COLS = [
    "puntuacion_crediticia_min", "puntuacion_crediticia_max", "puntuacion_crediticia_media",
    "importe_solicitado", "importe_financiado", "importe_no_financiado",
    "ratio_financiacion", "ratio_prestamo_ingresos", "ingresos_anuales", "cuota_mensual",
    "saldo_credito_revolving", "capital_pendiente", "total_pagado", "capital_pagado",
    "intereses_pagados", "importe_ultimo_pago",
]

# Columnas con símbolo % — se limpia el símbolo pero se conservan como puntos porcentuales
# (ej: "7.97%" → 7.97, NO → 0.0797)
_PCT_STRIP_COLS = ["tipo_interes", "porcentaje_uso_credito_revolving"]

_INT_COLS = [
    "impago_ultimos_2_anios", "consultas_credito_ultimos_6_meses",
    "lineas_credito_abiertas", "registros_publicos_negativos", "total_lineas_credito",
    "cuentas_hipotecarias", "bancarrotas_publicas",
]
_CAT_COLS = [
    "finalidad_prestamo", "estado_verificacion_ingresos",
    "tipo_solicitud", "grado_riesgo", "tipo_vivienda",
]

# Columnas que se eliminan del output final
_COLS_TO_DROP = [
    "estado_prestamo",           # derivada → es_default
    "fecha_emision",             # derivada → anios_historial_credito
    "fecha_primera_linea_credito",  # derivada → anios_historial_credito
    "fecha_ultimo_pago",
    "fecha_proximo_pago",
    "plan_pagos_activo",
    "capital_pagado",
    "capital_pendiente",
    "intereses_pagados",
    "importe_ultimo_pago",
    "total_pagado",
]


def _nullify(s: pd.Series) -> pd.Series:
    return s.str.strip().replace("", None)


def transform_credit(df: pd.DataFrame, for_inference: bool = False) -> pd.DataFrame:
    """Transformación model-ready del dataset de crédito (lógica de la rama pipeline).

    Cuando ``for_inference`` es True los datos provienen de una subida del
    frontend para inferencia batch: llegan SIN la columna objetivo
    (estado_prestamo), por lo que los pasos de filtrado por etiqueta (1) y de
    derivación del target (10) se omiten automáticamente — están protegidos por
    ``if "estado_prestamo" in df.columns``. El resto de la transformación es
    idéntica al path de entrenamiento.
    """
    df = df.copy()

    # ── 1. Filtrar filas sin label válido (data leakage) ─────────────────────
    if "estado_prestamo" in df.columns:
        lower_estado = df["estado_prestamo"].str.lower().str.strip()
        known_mask = lower_estado.isin(_IMPAGO_VALUES | _NO_IMPAGO_VALUES)
        dropped = (~known_mask).sum()
        if dropped > 0:
            logger.info("Dropped %d rows with unlabelled estado_prestamo (e.g. 'Recién emitido')", dropped)
        df = df[known_mask].copy()

    # ── 2. Columnas numéricas float ───────────────────────────────────────────
    for col in _FLOAT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(_nullify(df[col]), errors="coerce")

    # ── 3. Porcentajes — strip '%' pero conservar en puntos porcentuales ──────
    for col in _PCT_STRIP_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(
                _nullify(df[col]).str.replace("%", "", regex=False),
                errors="coerce",
            )

    # ── 4. Plazo prestamo: "36 meses" → 36 ───────────────────────────────────
    if "plazo_prestamo" in df.columns:
        df["plazo_prestamo"] = pd.to_numeric(
            df["plazo_prestamo"].str.extract(r"(\d+)", expand=False),
            errors="coerce",
        ).astype("Int64")

    # ── 5. Antigüedad laboral: "< 1 año" → 0, "10+ años" → 10, "5 años" → 5 ─
    if "antiguedad_laboral" in df.columns:
        raw = df["antiguedad_laboral"].fillna("").str.strip()
        lt1_mask = raw.str.contains(r"<\s*1", na=False)
        nums = pd.to_numeric(raw.str.extract(r"(\d+)", expand=False), errors="coerce").astype("Int64")
        nums[lt1_mask] = 0
        df["antiguedad_laboral_num"] = nums
        df = df.drop(columns=["antiguedad_laboral"])

    # ── 6. Columnas enteras ───────────────────────────────────────────────────
    for col in _INT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(_nullify(df[col]), errors="coerce").astype("Int64")

    # ── 7. Fechas (parsear antes del feature engineering) ────────────────────
    for col in ["fecha_emision", "fecha_primera_linea_credito"]:
        if col in df.columns:
            df[col] = pd.to_datetime(_nullify(df[col]), format="%d/%m/%Y", errors="coerce")

    # ── 8. Feature engineering ────────────────────────────────────────────────
    if "fecha_emision" in df.columns and "fecha_primera_linea_credito" in df.columns:
        df["anios_historial_credito"] = (
            (df["fecha_emision"] - df["fecha_primera_linea_credito"]).dt.days / 365.25
        )

    if "cuota_mensual" in df.columns and "ingresos_anuales" in df.columns:
        df["cuota_ingreso_ratio"] = df["cuota_mensual"] / (df["ingresos_anuales"] / 12)

    if "saldo_credito_revolving" in df.columns and "ingresos_anuales" in df.columns:
        df["saldo_revolving_ingresos_ratio"] = df["saldo_credito_revolving"] / df["ingresos_anuales"]

    if "lineas_credito_abiertas" in df.columns and "total_lineas_credito" in df.columns:
        df["utilizacion_lineas_ratio"] = df["lineas_credito_abiertas"] / df["total_lineas_credito"]
        df["lineas_inactivas"] = df["total_lineas_credito"] - df["lineas_credito_abiertas"]

    # ── 9. Columnas categóricas ───────────────────────────────────────────────
    for col in _CAT_COLS:
        if col in df.columns:
            df[col] = _nullify(df[col])

    # ── 10. Target: es_default (int 0/1) ─────────────────────────────────────
    if "estado_prestamo" in df.columns:
        lower_estado = df["estado_prestamo"].str.lower().fillna("")
        df["es_default"] = np.where(
            lower_estado.isin(_IMPAGO_VALUES), 1,
            np.where(lower_estado.isin(_NO_IMPAGO_VALUES), 0, np.nan),
        )
        df["es_default"] = pd.to_numeric(df["es_default"], errors="coerce").astype("Int64")

    # ── 11. Flag de fila sintética (0 para datos reales) ─────────────────────
    df["es_sintetico"] = 0

    # ── 12. Eliminar columnas de trabajo ─────────────────────────────────────
    df = df.drop(columns=[c for c in _COLS_TO_DROP if c in df.columns])

    logger.info("transform_credit: %d rows, %d columns", len(df), len(df.columns))
    return df
