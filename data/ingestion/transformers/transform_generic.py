"""Generic passthrough transform for user-created projects.

The only reshaping is sanitizing column names to BigQuery-valid identifiers, using
the SAME rule the API used when it loaded the model-ready table (POST /projects →
_safe_columns). This keeps the inbound feature names aligned with the champion's
preprocessor. No bespoke feature engineering — that stays per-dataset custom code.
"""
from __future__ import annotations

import re

import pandas as pd


def _safe_col(c: str) -> str:
    s = re.sub(r"[^0-9A-Za-z_]", "_", str(c)).strip("_") or "col"
    return f"c_{s}" if s[0].isdigit() else s


def transform_generic(df: pd.DataFrame, for_inference: bool = True) -> pd.DataFrame:
    out = df.copy()
    used: set[str] = set()
    cols: list[str] = []
    for c in out.columns:
        base = _safe_col(c)
        s, i = base, 1
        while s in used:
            s, i = f"{base}_{i}", i + 1
        used.add(s)
        cols.append(s)
    out.columns = cols
    return out
