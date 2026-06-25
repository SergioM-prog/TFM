from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

BQ_COLUMNS = [
    "season", "div", "match_date", "match_time", "hometeam", "awayteam",
    "fthg", "ftag", "ftr", "hthg", "htag", "htr", "referee",
    "h_shot", "a_shot", "hst", "ast", "hf", "af", "hc", "ac",
    "hy", "ay", "hr", "ar",
]


def transform_football(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype(str).str.strip().replace("", None)
    df = df.reindex(columns=BQ_COLUMNS)
    logger.info("Transformed %d football rows", len(df))
    return df
