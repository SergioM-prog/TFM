-- SQL script to initialize the database schema with its table.

CREATE SCHEMA IF NOT EXISTS raw_football_data;

CREATE TABLE IF NOT EXISTS raw_football_data.raw_matches (
    -- Key match information
    season      VARCHAR(20),
    div         VARCHAR(10),
    match_date  VARCHAR(50),
    match_time  VARCHAR(50),
    hometeam    VARCHAR(100),
    awayteam    VARCHAR(100),
    -- Results (Final and Half-Time)
    fthg        VARCHAR(50),
    ftag        VARCHAR(50),
    ftr         VARCHAR(50),
    hthg        VARCHAR(50),
    htag        VARCHAR(50),
    htr         VARCHAR(50),
    -- Match statistics
    referee     VARCHAR(100),
    h_shot      VARCHAR(50),
    a_shot      VARCHAR(50),    -- 'AS' is a reserved keyword in SQL, so we use 'A_SHOT' instead
    hst         VARCHAR(50),
    ast         VARCHAR(50),
    hf          VARCHAR(50),
    af          VARCHAR(50),
    hc          VARCHAR(50),
    ac          VARCHAR(50),
    hy          VARCHAR(50),
    ay          VARCHAR(50),
    hr          VARCHAR(50),
    ar          VARCHAR(50),
    -- Metadata
    extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (season, match_date, hometeam, awayteam)
);

-- Separate table for historical rankings (EPLStandings.csv)
CREATE TABLE IF NOT EXISTS raw_football_data.raw_standings (
    team VARCHAR(100), "2000" INT,
    "2001" INT, "2002" INT, "2003" INT, "2004" INT,
    "2005" INT, "2006" INT, "2007" INT, "2008" INT,
    "2009" INT, "2010" INT, "2011" INT, "2012" INT,
    "2013" INT, "2014" INT, "2015" INT, "2016" INT
);


-- ============================================================================
-- Credit default theme (impago_credito / df_completo_cr.csv)
-- Raw layer: all columns stored as TEXT (data has %, units like "36 meses",
-- dd/mm/yyyy dates and empty fields). Typing/cleaning belongs to a later layer.
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS raw_credit_data;

CREATE TABLE IF NOT EXISTS raw_credit_data.raw_loans (
    loan_id                                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    puntuacion_crediticia_min              TEXT,
    puntuacion_crediticia_max              TEXT,
    importe_solicitado                     TEXT,
    importe_financiado                     TEXT,
    ratio_prestamo_ingresos                TEXT,
    tipo_interes                           TEXT,
    plazo_prestamo                         TEXT,
    antiguedad_laboral                     TEXT,
    ingresos_anuales                       TEXT,
    finalidad_prestamo                     TEXT,
    estado_prestamo                        TEXT,
    cuota_mensual                          TEXT,
    estado_verificacion_ingresos           TEXT,
    fecha_emision                          TEXT,
    plan_pagos_activo                      TEXT,
    impago_ultimos_2_anios                 TEXT,
    fecha_primera_linea_credito            TEXT,
    consultas_credito_ultimos_6_meses      TEXT,
    lineas_credito_abiertas                TEXT,
    registros_publicos_negativos           TEXT,
    saldo_credito_revolving                TEXT,
    porcentaje_uso_credito_revolving       TEXT,
    total_lineas_credito                   TEXT,
    capital_pendiente                      TEXT,
    total_pagado                           TEXT,
    capital_pagado                         TEXT,
    intereses_pagados                      TEXT,
    fecha_ultimo_pago                      TEXT,
    importe_ultimo_pago                    TEXT,
    fecha_proximo_pago                     TEXT,
    tipo_solicitud                         TEXT,
    cuentas_hipotecarias                   TEXT,
    bancarrotas_publicas                   TEXT,
    grado_riesgo                           TEXT,
    tipo_vivienda                          TEXT,
    puntuacion_crediticia_media            TEXT,
    importe_no_financiado                  TEXT,
    ratio_financiacion                     TEXT
);


-- ============================================================================
-- Metadata: data dictionaries (one row per variable)
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS metadatos;

CREATE TABLE IF NOT EXISTS metadatos.diccionario_impago_credito (
    nombre       VARCHAR(100),
    explicacion  TEXT
);

-- ============================================================================
-- Telco churn — raw layer (all columns TEXT)
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS raw_telco_data;

CREATE TABLE IF NOT EXISTS raw_telco_data.raw_telco_customers (
    "customerID"       TEXT,
    gender             TEXT,
    "SeniorCitizen"    TEXT,
    "Partner"          TEXT,
    "Dependents"       TEXT,
    tenure             TEXT,
    "PhoneService"     TEXT,
    "MultipleLines"    TEXT,
    "InternetService"  TEXT,
    "OnlineSecurity"   TEXT,
    "OnlineBackup"     TEXT,
    "DeviceProtection" TEXT,
    "TechSupport"      TEXT,
    "StreamingTV"      TEXT,
    "StreamingMovies"  TEXT,
    "Contract"         TEXT,
    "PaperlessBilling" TEXT,
    "PaymentMethod"    TEXT,
    "MonthlyCharges"   TEXT,
    "TotalCharges"     TEXT,
    "Churn"            TEXT
);

-- ============================================================================
-- PaySim fraud — raw layer (all columns TEXT)
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS raw_paysim_data;

CREATE TABLE IF NOT EXISTS raw_paysim_data.raw_paysim_transactions (
    step             TEXT,
    type             TEXT,
    amount           TEXT,
    "oldbalanceOrg"  TEXT,
    "newbalanceOrig" TEXT,
    "oldbalanceDest" TEXT,
    "newbalanceDest" TEXT,
    "isFraud"        TEXT
);
