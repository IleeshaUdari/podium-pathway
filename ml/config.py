"""Configuration constants for Podium Pathway ML and statistical pipelines."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DUCKDB_PATH = ROOT_DIR / "data" / "processed" / "podium_pathway.duckdb"
ARTIFACTS_DIR = ROOT_DIR / "ml" / "artifacts"
MODEL_BUNDLE_PATH = ARTIFACTS_DIR / "model_bundle.joblib"
METRICS_REPORT_PATH = ARTIFACTS_DIR / "metrics_report.json"
SPORT_SEPARATION_PATH = ARTIFACTS_DIR / "sport_separation_stats.json"
TASK2_TRENDS_PATH = ARTIFACTS_DIR / "task2_trend_stats.json"
MODEL_CARD_PATH = ARTIFACTS_DIR / "model_card.md"

RANDOM_STATE = 42
N_CV_SPLITS = 5
TEMPORAL_HOLDOUT_START_YEAR = 2014  # Train: 1996-2012, Temporal Holdout: 2014 & 2016

# Sample-size reliability thresholds (justified via quantile order-statistic precision)
MIN_RELIABLE_SAMPLE = 30
MIN_CAUTION_SAMPLE = 15

# Bootstrap resamples for effect-size confidence intervals
BOOTSTRAP_RESAMPLES = 400

NUMERIC_FEATURES = [
    "Age",
    "HeightCm",
    "WeightKg",
    "Bmi",
    "PonderalIndex",
    "SportSexAgeZ",
    "SportSexHeightZ",
    "SportSexWeightZ",
    "SportSexBmiZ",
    "MahalanobisDistToMedallist",
    "AgeVsMedallistPeak",
    "AgeVsMedallistPeakSq",
    "MissingHeightFlag",
    "MissingWeightFlag",
    "MissingAgeFlag",
]

CATEGORICAL_FEATURES = ["Sex", "Season", "Sport"]
