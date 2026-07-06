"""
Crea (idempotente) los objetos BigQuery que necesitan los pipelines multi-proyecto:

  - telco_ml.df_modelado_telco   — feature engineering desde telco_data.telco_customers
  - paysim_ml.df_modelado_paysim — desde paysim_data.paysim_transactions
  - ml_monitoring.training_runs  — registro de experimentos de entrenamiento

Uso:
  python -m mlops.scripts.bootstrap_ml_datasets --project tfm-ms-497614
"""
from __future__ import annotations

import argparse

from google.cloud import bigquery

LOCATION = "europe-west1"

# Feature engineering telco: binarias Yes/No -> 1/0, servicios con
# "No internet/phone service" -> 0, TotalCharges a FLOAT (vacíos -> NULL),
# target churn 0/1. Las 5 columnas de cat_cols de la config quedan como STRING.
TELCO_SQL = """
CREATE OR REPLACE TABLE `{p}.telco_ml.df_modelado_telco` AS
SELECT
  gender,
  SeniorCitizen                                            AS senior_citizen,
  IF(Partner = 'Yes', 1, 0)                                AS partner,
  IF(Dependents = 'Yes', 1, 0)                             AS dependents,
  tenure,
  IF(PhoneService = 'Yes', 1, 0)                           AS phone_service,
  MultipleLines,
  InternetService,
  IF(OnlineSecurity = 'Yes', 1, 0)                         AS online_security,
  IF(OnlineBackup = 'Yes', 1, 0)                           AS online_backup,
  IF(DeviceProtection = 'Yes', 1, 0)                       AS device_protection,
  IF(TechSupport = 'Yes', 1, 0)                            AS tech_support,
  IF(StreamingTV = 'Yes', 1, 0)                            AS streaming_tv,
  IF(StreamingMovies = 'Yes', 1, 0)                        AS streaming_movies,
  Contract,
  IF(PaperlessBilling = 'Yes', 1, 0)                       AS paperless_billing,
  PaymentMethod,
  MonthlyCharges                                           AS monthly_charges,
  TotalCharges                                             AS total_charges,
  SAFE_DIVIDE(TotalCharges, NULLIF(tenure, 0))             AS avg_monthly_spend,
  IF(Churn = 'Yes', 1, 0)                                  AS churn
FROM `{p}.telco_data.telco_customers`
"""

PAYSIM_SQL = """
CREATE OR REPLACE TABLE `{p}.paysim_ml.df_modelado_paysim` AS
SELECT
  step,
  type,
  amount,
  oldbalanceOrg,
  newbalanceOrig,
  oldbalanceDest,
  newbalanceDest,
  -- errores de balance: señal clásica de fraude en PaySim
  ROUND(oldbalanceOrg - amount - newbalanceOrig, 2)  AS error_balance_orig,
  ROUND(oldbalanceDest + amount - newbalanceDest, 2) AS error_balance_dest,
  isFraud
FROM `{p}.paysim_data.paysim_transactions`
"""

TRAINING_RUNS_SQL = """
CREATE TABLE IF NOT EXISTS `{p}.ml_monitoring.training_runs` (
  run_id              STRING NOT NULL,
  model_name          STRING NOT NULL,
  created_at          TIMESTAMP NOT NULL,
  feature_engineering STRING,
  hp_strategy         STRING,
  param_source        STRING,
  hyperparams         STRING,
  roc_auc             FLOAT64,
  average_precision   FLOAT64,
  gini                FLOAT64,
  optimal_threshold   FLOAT64,
  n_train_rows        INT64,
  n_test_rows         INT64,
  train_window_rows   INT64,
  train_offset_rows   INT64,
  registered          BOOL,
  model_version       STRING,
  pipeline_job        STRING
)
"""


def main(project: str) -> None:
    client = bigquery.Client(project=project)
    for ds in ["telco_ml", "paysim_ml"]:
        dataset = bigquery.Dataset(f"{project}.{ds}")
        dataset.location = LOCATION
        client.create_dataset(dataset, exists_ok=True)
        print(f"dataset ok: {ds}")

    for name, sql in [
        ("telco_ml.df_modelado_telco", TELCO_SQL),
        ("paysim_ml.df_modelado_paysim", PAYSIM_SQL),
        ("ml_monitoring.training_runs", TRAINING_RUNS_SQL),
    ]:
        client.query(sql.format(p=project)).result()
        print(f"tabla ok: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="tfm-ms-497614")
    args = parser.parse_args()
    main(args.project)
