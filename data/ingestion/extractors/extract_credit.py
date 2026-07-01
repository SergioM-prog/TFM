from __future__ import annotations

import logging
import os
from collections.abc import Generator

import pandas as pd

logger = logging.getLogger(__name__)

_BUCKET = os.getenv("GCS_BUCKET", "tfm-ms-497614-raw-data-bucket-dev")
_PREFIX = os.getenv("GCS_CREDIT_PREFIX", "credit_data")
CREDIT_GCS_URI = f"gs://{_BUCKET}/{_PREFIX}/df_completo_cr.csv"

CHUNK_SIZE = 50_000

COLUMNS = [
    "puntuacion_crediticia_min", "puntuacion_crediticia_max", "importe_solicitado",
    "importe_financiado", "ratio_prestamo_ingresos", "tipo_interes", "plazo_prestamo",
    "antiguedad_laboral", "ingresos_anuales", "finalidad_prestamo", "estado_prestamo",
    "cuota_mensual", "estado_verificacion_ingresos", "fecha_emision", "plan_pagos_activo",
    "impago_ultimos_2_anios", "fecha_primera_linea_credito",
    "consultas_credito_ultimos_6_meses", "lineas_credito_abiertas",
    "registros_publicos_negativos", "saldo_credito_revolving",
    "porcentaje_uso_credito_revolving", "total_lineas_credito", "capital_pendiente",
    "total_pagado", "capital_pagado", "intereses_pagados", "fecha_ultimo_pago",
    "importe_ultimo_pago", "fecha_proximo_pago", "tipo_solicitud", "cuentas_hipotecarias",
    "bancarrotas_publicas", "grado_riesgo", "tipo_vivienda", "puntuacion_crediticia_media",
    "importe_no_financiado", "ratio_financiacion",
]


def extract_credit(
    source: str = CREDIT_GCS_URI, for_inference: bool = False
) -> Generator[pd.DataFrame, None, None] | pd.DataFrame | None:
    """
    Lee el CSV de crédito. Acepta ruta GCS (gs://...) o ruta local.

    - Entrenamiento (for_inference=False): devuelve un GENERADOR que produce
      chunks de CHUNK_SIZE filas (memoria acotada) — comportamiento original.
    - Inferencia (for_inference=True): la subida del frontend llega SIN la
      columna objetivo (estado_prestamo); el fichero es pequeño, así que se lee
      completo como un único DataFrame y se devuelve directamente.
    """
    is_gcs = source.startswith("gs://")

    if is_gcs:
        import gcsfs
        fs = gcsfs.GCSFileSystem()
        exists = fs.exists(source.removeprefix("gs://"))
    else:
        import os
        exists = os.path.exists(source)

    if not exists:
        logger.warning("Credit file not found: %s — skipping", source)
        return None if for_inference else iter(())

    if for_inference:
        usecols = [c for c in COLUMNS if c != "estado_prestamo"]
        df = pd.read_csv(
            source,
            sep=";",
            usecols=usecols,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
        logger.info("Extracted %d credit rows for inference (full load)", len(df))
        return df

    return _iter_credit_chunks(source)


def _iter_credit_chunks(source: str) -> Generator[pd.DataFrame, None, None]:
    reader = pd.read_csv(
        source,
        sep=";",
        usecols=COLUMNS,
        dtype=str,
        keep_default_na=False,
        chunksize=CHUNK_SIZE,
        encoding="utf-8-sig",
    )
    for i, chunk in enumerate(reader):
        logger.info("Extracted credit chunk %d (%d rows)", i + 1, len(chunk))
        yield chunk
