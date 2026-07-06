"""
Genera un dataset sintético estilo PaySim (el PaySim original ya es sintético)
con las 8 columnas model-ready que consume data/ingestion/etl_paysim.py.

Reproduce las propiedades clave del original: mix de tipos de transacción,
importes log-normales por tipo, fraude (~0.13%) solo en TRANSFER/CASH_OUT con
patrón de vaciado de cuenta, y balances coherentes con ceros frecuentes.

Uso:
  python -m mlops.scripts.generate_paysim_data --rows 500000 --out paysim.csv
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

TYPES = ["CASH_OUT", "PAYMENT", "CASH_IN", "TRANSFER", "DEBIT"]
TYPE_PROBS = [0.35, 0.34, 0.22, 0.08, 0.01]
# (mu, sigma) de la log-normal de importes por tipo
AMOUNT_PARAMS = {
    "CASH_OUT": (11.2, 1.0),
    "PAYMENT":  (9.0, 1.0),
    "CASH_IN":  (11.6, 0.9),
    "TRANSFER": (12.4, 1.2),
    "DEBIT":    (8.5, 1.1),
}
FRAUD_RATE = 0.0013  # sobre el total; solo en TRANSFER y CASH_OUT


def generate(rows: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    step = rng.integers(1, 745, size=rows)  # 744 horas = 30 días
    ttype = rng.choice(TYPES, size=rows, p=TYPE_PROBS)

    amount = np.empty(rows)
    for t, (mu, sigma) in AMOUNT_PARAMS.items():
        mask = ttype == t
        amount[mask] = rng.lognormal(mu, sigma, size=mask.sum())
    amount = amount.round(2)

    old_org = np.where(
        rng.random(rows) < 0.55,
        rng.lognormal(10.5, 1.5, size=rows),
        0.0,
    ).round(2)
    new_org = np.maximum(old_org - amount, 0.0).round(2)

    old_dest = np.where(
        rng.random(rows) < 0.5,
        rng.lognormal(12.0, 1.6, size=rows),
        0.0,
    ).round(2)
    # PAYMENT/DEBIT van a comercios: balance destino no observable (0, como en PaySim)
    merchant = np.isin(ttype, ["PAYMENT", "DEBIT"])
    old_dest[merchant] = 0.0
    new_dest = np.where(merchant, 0.0, old_dest + amount).round(2)

    # Fraude: TRANSFER/CASH_OUT que vacían la cuenta de origen
    is_fraud = np.zeros(rows, dtype=int)
    eligible = np.flatnonzero(np.isin(ttype, ["TRANSFER", "CASH_OUT"]))
    n_fraud = int(rows * FRAUD_RATE)
    fraud_idx = rng.choice(eligible, size=n_fraud, replace=False)
    is_fraud[fraud_idx] = 1
    # patrón: importe = balance completo, cuenta origen queda a 0, destino no recibe
    old_org[fraud_idx] = rng.lognormal(13.0, 1.0, size=n_fraud).round(2)
    amount[fraud_idx] = old_org[fraud_idx]
    new_org[fraud_idx] = 0.0
    new_dest[fraud_idx] = 0.0

    return pd.DataFrame({
        "step": step,
        "type": ttype,
        "amount": amount,
        "oldbalanceOrg": old_org,
        "newbalanceOrig": new_org,
        "oldbalanceDest": old_dest,
        "newbalanceDest": new_dest,
        "isFraud": is_fraud,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="paysim_synthetic.csv")
    args = parser.parse_args()

    df = generate(args.rows, args.seed)
    df.to_csv(args.out, index=False)
    print(f"{len(df):,} filas -> {args.out}  (fraude: {df.isFraud.mean():.4%})")
