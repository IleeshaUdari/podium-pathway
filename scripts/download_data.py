"""Reproducible data acquisition and initial profiling for Podium Pathway.

Downloads the official Figshare Olympic athlete-events dataset (Griffin, 2018;
DOI: 10.6084/m9.figshare.6121274.v1) and companion NOC regions table, verifies
row counts and schema integrity, and logs dataset checksums.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"

ATHLETE_EVENTS_URL = "https://ndownloader.figshare.com/files/11693840"
NOC_REGIONS_URL = (
    "https://raw.githubusercontent.com/rgriff23/Olympic_history/master/data/noc_regions.csv"
)

EXPECTED_COLUMNS = [
    "ID",
    "Name",
    "Sex",
    "Age",
    "Height",
    "Weight",
    "Team",
    "NOC",
    "Games",
    "Year",
    "Season",
    "City",
    "Sport",
    "Event",
    "Medal",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_file(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "PodiumPathway-DataIngestion/1.0"},
    )
    print(f"Downloading {url} -> {destination} ...")
    with urllib.request.urlopen(req, timeout=120) as resp, destination.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    print(f"Saved {destination.name} ({destination.stat().st_size:,} bytes)")


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    athlete_csv = RAW_DIR / "athlete_events.csv"
    noc_csv = RAW_DIR / "noc_regions.csv"

    if not athlete_csv.exists() or athlete_csv.stat().st_size < 40_000_000:
        _download_file(ATHLETE_EVENTS_URL, athlete_csv)
    else:
        print(f"Using existing {athlete_csv} ({athlete_csv.stat().st_size:,} bytes)")

    if not noc_csv.exists() or noc_csv.stat().st_size < 1_000:
        _download_file(NOC_REGIONS_URL, noc_csv)
    else:
        print(f"Using existing {noc_csv} ({noc_csv.stat().st_size:,} bytes)")

    df = pd.read_csv(athlete_csv, na_values=["NA"], keep_default_na=True)
    noc_df = pd.read_csv(noc_csv)

    if list(df.columns) != EXPECTED_COLUMNS:
        raise RuntimeError(f"Unexpected columns: {list(df.columns)} != {EXPECTED_COLUMNS}")

    scope = df[(df["Year"] >= 1996) & (df["Year"] <= 2016)]
    summer_games = sorted(scope[scope["Season"] == "Summer"]["Games"].unique().tolist())
    winter_games = sorted(scope[scope["Season"] == "Winter"]["Games"].unique().tolist())

    summary = {
        "athlete_events_rows": int(len(df)),
        "athlete_events_sha256": _sha256(athlete_csv),
        "noc_regions_rows": int(len(noc_df)),
        "noc_regions_sha256": _sha256(noc_csv),
        "columns": list(df.columns),
        "scope_1996_2016_rows": int(len(scope)),
        "scope_summer_games_count": len(summer_games),
        "scope_summer_games": summer_games,
        "scope_winter_games_count": len(winter_games),
        "scope_winter_games": winter_games,
        "scope_age_min_max": [float(scope["Age"].min()), float(scope["Age"].max())],
        "scope_height_min_max": [float(scope["Height"].min()), float(scope["Height"].max())],
        "scope_weight_min_max": [float(scope["Weight"].min()), float(scope["Weight"].max())],
        "scope_missing_pct": {
            "Age": round(float(scope["Age"].isna().mean() * 100), 3),
            "Height": round(float(scope["Height"].isna().mean() * 100), 3),
            "Weight": round(float(scope["Weight"].isna().mean() * 100), 3),
            "Medal": round(float(scope["Medal"].isna().mean() * 100), 3),
        },
        "unmapped_nocs_in_scope": sorted(
            set(scope["NOC"].dropna().unique()) - set(noc_df["NOC"].dropna().unique())
        ),
    }

    manifest_path = ROOT_DIR / "data" / "manifest.json"
    manifest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
