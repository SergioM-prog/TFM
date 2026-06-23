"""Build load-ready CSVs for BigQuery from the unified datasets/ folder.

Each output CSV has a header and its columns in the exact order of the
matching BigQuery JSON schema, so `bq load` maps columns by position
correctly. Missing source files are skipped (not an error).
"""
from __future__ import annotations

import argparse
import glob
import os

import pandas as pd

MATCH_COLUMNS = [
    "season", "div", "match_date", "match_time", "hometeam", "awayteam",
    "fthg", "ftag", "ftr", "hthg", "htag", "htr", "referee",
    "h_shot", "a_shot", "hst", "ast", "hf", "af", "hc", "ac",
    "hy", "ay", "hr", "ar",
]
STANDINGS_COLUMNS = ["team"] + [f"y{y}" for y in range(2000, 2017)]


def _write(df: pd.DataFrame, out_dir: str, name: str) -> None:
    path = os.path.join(out_dir, name)
    df.to_csv(path, index=False)
    print(f"  wrote {path} ({len(df)} rows)")


def prepare_football(datasets_dir: str, out_dir: str) -> None:
    base = os.path.join(datasets_dir, "premier_league")
    season_files = sorted(glob.glob(os.path.join(base, "**", "20*.csv"), recursive=True))
    frames = []
    for f in season_files:
        season = os.path.splitext(os.path.basename(f))[0]
        df = pd.read_csv(f, encoding="unicode_escape")
        df.columns = [c.lower() for c in df.columns]
        df = df.rename(columns={"date": "match_date", "time": "match_time",
                                "hs": "h_shot", "as": "a_shot"})
        df["season"] = season
        df = df.reindex(columns=MATCH_COLUMNS)
        frames.append(df)
    if frames:
        _write(pd.concat(frames, ignore_index=True), out_dir, "raw_matches.csv")
    else:
        print("  football: no season CSVs found, skipping raw_matches")

    standings = os.path.join(base, "EPLStandings.csv")
    if os.path.exists(standings):
        df = pd.read_csv(standings)
        df.columns = ["team"] + [f"y{c}" for c in df.columns[1:]]
        df = df.reindex(columns=STANDINGS_COLUMNS)
        _write(df, out_dir, "raw_standings.csv")
    else:
        print("  football: EPLStandings.csv not found, skipping raw_standings")


def passthrough(src: str, out_dir: str, name: str) -> None:
    """Copy a CSV as-is (already schema-aligned) if present."""
    if os.path.exists(src):
        df = pd.read_csv(src, dtype=str, keep_default_na=False)
        _write(df, out_dir, name)
    else:
        print(f"  skip (absent): {src}")


def prepare_credit_dictionary(datasets_dir: str, out_dir: str) -> None:
    """The dictionary CSV is ';'-delimited with a BOM and capitalized headers;
    normalize to two comma-separated columns named to match the BQ schema."""
    src = os.path.join(datasets_dir, "impago_credito", "ExplicacionVariables.csv")
    if not os.path.exists(src):
        print(f"  skip (absent): {src}")
        return
    df = pd.read_csv(src, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = ["nombre", "explicacion"]
    _write(df, out_dir, "diccionario_impago_credito.csv")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--datasets-dir", default="datasets")
    parser.add_argument("--out-dir", default="build/bq")
    args = parser.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    print("Preparing football...")
    prepare_football(args.datasets_dir, args.out_dir)

    print("Preparing credit...")
    passthrough(os.path.join(args.datasets_dir, "impago_credito", "df_completo_cr.csv"),
                args.out_dir, "raw_loans.csv")
    prepare_credit_dictionary(args.datasets_dir, args.out_dir)

    print("Preparing telco...")
    passthrough(os.path.join(args.datasets_dir, "telco_churn", "WA_Fn-UseC_-Telco-Customer-Churn.csv"),
                args.out_dir, "raw_telco_customers.csv")

    print("Preparing paysim...")
    passthrough(os.path.join(args.datasets_dir, "paysim_fraud", "paysim_clean_initial.csv"),
                args.out_dir, "raw_paysim_transactions.csv")

    print("Done.")


if __name__ == "__main__":
    main()
