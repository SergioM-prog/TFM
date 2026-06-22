import os
import glob
import psycopg2


def get_connection():
    """Raw psycopg2 connection (needed for fast COPY)."""
    return psycopg2.connect(
        dbname=os.getenv("POSTGRES_DB", "tfmsolutionsdb"),
        user=os.getenv("POSTGRES_USER", "admin"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host="db",  # service name in docker-compose
        port=os.getenv("POSTGRES_PORT", "5432"),
    )


def copy_csv(cur, table, file_path, delimiter=";", columns=None):
    """Truncate the target table and bulk-load a CSV via PostgreSQL COPY.

    Loaded as raw text. encoding='utf-8-sig' strips the BOM if present.
    The CSV header row is skipped (HEADER true). If `columns` is given, COPY
    maps the CSV to exactly those columns (needed when the table has extra
    auto-generated columns such as an identity PK that are NOT in the CSV).
    """
    cur.execute(f"TRUNCATE TABLE {table} RESTART IDENTITY;")
    col_list = f" ({', '.join(columns)})" if columns else ""
    sql = (
        f"COPY {table}{col_list} FROM STDIN "
        f"WITH (FORMAT csv, HEADER true, DELIMITER '{delimiter}')"
    )
    with open(file_path, "r", encoding="utf-8-sig") as f:
        cur.copy_expert(sql, f)


def ingest_credit():
    base_path = "/app/datasets/impago_credito"

    conn = get_connection()
    conn.autocommit = False
    cur = conn.cursor()

    RAW_LOANS_COLUMNS = [
        "puntuacion_crediticia_min", "puntuacion_crediticia_max", "importe_solicitado",
        "importe_financiado", "ratio_prestamo_ingresos", "tipo_interes", "plazo_prestamo",
        "antiguedad_laboral", "ingresos_anuales", "finalidad_prestamo", "estado_prestamo",
        "cuota_mensual", "estado_verificacion_ingresos", "fecha_emision", "plan_pagos_activo",
        "impago_ultimos_2_anios", "fecha_primera_linea_credito", "consultas_credito_ultimos_6_meses",
        "lineas_credito_abiertas", "registros_publicos_negativos", "saldo_credito_revolving",
        "porcentaje_uso_credito_revolving", "total_lineas_credito", "capital_pendiente",
        "total_pagado", "capital_pagado", "intereses_pagados", "fecha_ultimo_pago",
        "importe_ultimo_pago", "fecha_proximo_pago", "tipo_solicitud", "cuentas_hipotecarias",
        "bancarrotas_publicas", "grado_riesgo", "tipo_vivienda", "puntuacion_crediticia_media",
        "importe_no_financiado", "ratio_financiacion",
    ]

    # 1. MAIN CREDIT DATASET (df_completo_cr.csv) -- large file (~1.1 GB)
    #    It is gitignored, so it may not be present in every checkout: skip gracefully.
    loans_matches = glob.glob(os.path.join(base_path, "**", "df_completo_cr.csv"), recursive=True)
    if loans_matches:
        loans_file = loans_matches[0]
        print(f"Loading credit dataset (COPY) from: {loans_file}")
        copy_csv(cur, "raw_credit_data.raw_loans", loans_file, columns=RAW_LOANS_COLUMNS)
        cur.execute("SELECT COUNT(*) FROM raw_credit_data.raw_loans;")
        print(f"Credit dataset loaded: {cur.fetchone()[0]} rows.")
    else:
        print("df_completo_cr.csv not found (it is gitignored) -- skipping credit data load.")

    # 2. DATA DICTIONARY (ExplicacionVariables.csv) -- small reference table
    dict_matches = glob.glob(os.path.join(base_path, "**", "ExplicacionVariables.csv"), recursive=True)
    if dict_matches:
        dict_file = dict_matches[0]
        print(f"Loading data dictionary (COPY) from: {dict_file}")
        copy_csv(cur, "raw_credit_data.diccionario_impago_credito", dict_file)
        cur.execute("SELECT COUNT(*) FROM raw_credit_data.diccionario_impago_credito;")
        print(f"Data dictionary loaded: {cur.fetchone()[0]} variables.")
    else:
        print("ExplicacionVariables.csv not found -- skipping dictionary load.")

    conn.commit()
    cur.close()
    conn.close()


if __name__ == "__main__":
    ingest_credit()
