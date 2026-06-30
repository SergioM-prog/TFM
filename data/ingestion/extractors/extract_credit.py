from __future__ import annotations

import logging
import os

import gcsfs
import pandas as pd

logger = logging.getLogger(__name__)

_BUCKET = os.getenv("GCS_BUCKET", "tfm-ms-497614-raw-data-bucket-dev")
_PREFIX = os.getenv("GCS_CREDIT_PREFIX", "credit_data")
_FILE = os.getenv("GCS_CREDIT_FILE", "df_completo_cr.csv")
CREDIT_GCS_URI = f"gs://{_BUCKET}/{_PREFIX}/{_FILE}"

# Columns kept as raw text and parsed/cleaned by the transformer (percentages
# with "%", "36 meses", "10+ años", dates dd/mm/aaaa, categorical text).
_TEXT_COLS = [
    "tipo_interes", "porcentaje_uso_credito_revolving", "plazo_prestamo",
    "antiguedad_laboral", "fecha_emision", "fecha_primera_linea_credito",
    "estado_prestamo", "finalidad_prestamo", "estado_verificacion_ingresos",
    "tipo_solicitud", "grado_riesgo", "tipo_vivienda",
]
# Columns already numeric in the source CSV (read directly to save memory).
_NUMERIC_COLS = [
    "puntuacion_crediticia_min", "puntuacion_crediticia_max", "puntuacion_crediticia_media",
    "importe_solicitado", "importe_financiado", "importe_no_financiado", "ratio_financiacion",
    "ingresos_anuales", "cuota_mensual", "saldo_credito_revolving",
    "impago_ultimos_2_anios", "consultas_credito_ultimos_6_meses", "lineas_credito_abiertas",
    "registros_publicos_negativos", "total_lineas_credito", "cuentas_hipotecarias",
    "bancarrotas_publicas",
]
USECOLS = _TEXT_COLS + _NUMERIC_COLS
_DTYPES = {**{c: "string" for c in _TEXT_COLS}, **{c: "float64" for c in _NUMERIC_COLS}}


def extract_credit(
    gcs_uri: str = CREDIT_GCS_URI, for_inference: bool = False
) -> pd.DataFrame | None:
    fs = gcsfs.GCSFileSystem()
    gcs_path = gcs_uri.removeprefix("gs://")
    if not fs.exists(gcs_path):
        logger.warning("Credit file not found in GCS: %s — skipping", gcs_uri)
        return None

    # Frontend uploads for inference arrive without the target source column
    # (estado_prestamo), so drop it from the read selection to avoid a usecols
    # mismatch; the transformer skips the target derivation accordingly.
    usecols = USECOLS
    dtypes = _DTYPES
    if for_inference:
        usecols = [c for c in USECOLS if c != "estado_prestamo"]
        dtypes = {c: t for c, t in _DTYPES.items() if c != "estado_prestamo"}

    # Full in-memory load (not chunked): the training transformation needs
    # global statistics (median imputation) and the original row order
    # (es_sintetico flag), which a chunked read cannot provide in a single pass.
    # Only the columns required by the model-ready output are read, dropping the
    # leakage columns (capital_pendiente, total_pagado, fecha_ultimo_pago, ...)
    # already at read time to keep memory bounded.
    df = pd.read_csv(gcs_uri, sep=";", usecols=usecols, dtype=dtypes)
    logger.info("Extracted %d credit rows (full load)", len(df))
    return df
