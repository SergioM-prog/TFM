from __future__ import annotations

import logging
import os

import gcsfs
import pandas as pd

logger = logging.getLogger(__name__)

_BUCKET = os.getenv("GCS_BUCKET", "tfm-ms-497614-raw-data-bucket-dev")
_PREFIX = os.getenv("GCS_FOOTBALL_PREFIX", "football_data")

_MATCH_COLUMNS = [
    "season", "div", "match_date", "match_time", "hometeam", "awayteam",
    "fthg", "ftag", "ftr", "hthg", "htag", "htr", "referee",
    "h_shot", "a_shot", "hst", "ast", "hf", "af", "hc", "ac",
    "hy", "ay", "hr", "ar",
]


def extract_football(bucket: str = _BUCKET, prefix: str = _PREFIX) -> pd.DataFrame | None:
    fs = gcsfs.GCSFileSystem()
    season_paths = sorted(fs.glob(f"{bucket}/{prefix}/20*.csv"))
    if not season_paths:
        logger.warning("No football season CSVs found in gs://%s/%s — skipping", bucket, prefix)
        return None

    standings_path = f"{bucket}/{prefix}/EPLStandings.csv"
    if fs.exists(standings_path):
        logger.info("EPLStandings.csv found at gs://%s (not loaded by this extractor)", standings_path)

    frames = []
    for gcs_path in season_paths:
        season = os.path.splitext(os.path.basename(gcs_path))[0]
        df = pd.read_csv(
            f"gs://{gcs_path}",
            encoding="unicode_escape",
            dtype=str,
            keep_default_na=False,
        )
        df.columns = [c.lower() for c in df.columns]
        df = df.rename(columns={"date": "match_date", "time": "match_time",
                                 "hs": "h_shot", "as": "a_shot"})
        df["season"] = season
        df = df.reindex(columns=_MATCH_COLUMNS)
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True)
    logger.info(
        "Extracted %d football rows from %d season files", len(combined), len(season_paths)
    )
    return combined
