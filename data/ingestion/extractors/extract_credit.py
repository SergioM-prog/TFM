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


def extract_credit(source: str = CREDIT_GCS_URI) -> Generator[pd.DataFrame, None, None]:
    """
    Lee el CSV de crédito en chunks. Acepta ruta GCS (gs://...) o ruta local.
    """
    is_gcs = source.startswith("gs://")

    if is_gcs:
        import gcsfs
        fs = gcsfs.GCSFileSystem()
        gcs_path = source.removeprefix("gs://")
        if not fs.exists(gcs_path):
            logger.warning("Credit file not found in GCS: %s — skipping", source)
            return
    else:
        import os
        if not os.path.exists(source):
            logger.warning("Credit file not found locally: %s — skipping", source)
            return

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
