"""Inference and local explanation engine for Podium Pathway ML scorer."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.config import METRICS_REPORT_PATH, MODEL_BUNDLE_PATH, SPORT_SEPARATION_PATH


@lru_cache(maxsize=1)
def load_bundle() -> dict[str, Any]:
    if not MODEL_BUNDLE_PATH.exists():
        raise FileNotFoundError(
            f"Trained ML bundle not found at {MODEL_BUNDLE_PATH}. Run `python -m ml.train` first."
        )
    return joblib.load(MODEL_BUNDLE_PATH)


@lru_cache(maxsize=1)
def load_metrics_report() -> dict[str, Any]:
    if not METRICS_REPORT_PATH.exists():
        raise FileNotFoundError(f"Missing metrics report: {METRICS_REPORT_PATH}")
    return json.loads(METRICS_REPORT_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_separation_stats() -> dict[str, Any]:
    if not SPORT_SEPARATION_PATH.exists():
        raise FileNotFoundError(f"Missing sport separation stats: {SPORT_SEPARATION_PATH}")
    return json.loads(SPORT_SEPARATION_PATH.read_text(encoding="utf-8"))


def score_athlete_profile(
    sport: str,
    sex: str,
    season: str,
    age: float,
    height_cm: float,
    weight_kg: float,
    sport_medallist_rate: float | None = None,
) -> dict[str, Any]:
    """Scores a candidate physical profile and computes sensitivity-based local attributions."""
    bundle = load_bundle()
    model = bundle["calibrated_model"]
    feat_builder = bundle["feature_builder"]

    row = pd.DataFrame(
        [
            {
                "Sex": sex,
                "Sport": sport,
                "Season": season,
                "Age": float(age),
                "HeightCm": float(height_cm),
                "WeightKg": float(weight_kg),
            }
        ]
    )

    eng = feat_builder.transform(row).iloc[0]
    prob = float(model.predict_proba(row)[0, 1])

    # Baseline probability at Sport x Sex median profile (for interpretable local attribution!)
    stats = feat_builder.group_stats_.get((sport, sex))
    if stats is not None:
        ref_age = stats["age_med"]
        ref_ht = stats["ht_med"]
        ref_wt = stats["wt_med"]
    else:
        ref_age, ref_ht, ref_wt = float(age), float(height_cm), float(weight_kg)

    ref_row = pd.DataFrame(
        [
            {
                "Sex": sex,
                "Sport": sport,
                "Season": season,
                "Age": ref_age,
                "HeightCm": ref_ht,
                "WeightKg": ref_wt,
            }
        ]
    )
    ref_prob = float(model.predict_proba(ref_row)[0, 1])

    # Marginal feature perturbation attributions vs SportxSex median baseline
    attributions: list[dict[str, Any]] = []
    for label, col, val in [
        ("Age (years)", "Age", float(age)),
        ("Height (cm)", "HeightCm", float(height_cm)),
        ("Weight (kg)", "WeightKg", float(weight_kg)),
    ]:
        perturbed = ref_row.copy()
        perturbed[col] = val
        p_pert = float(model.predict_proba(perturbed)[0, 1])
        delta_pct = (p_pert - ref_prob) * 100.0
        attributions.append(
            {
                "dimension": label,
                "input_value": round(val, 2),
                "cohort_median": round(float(ref_row.iloc[0][col]), 2),
                "likelihood_delta_pct_pts": round(delta_pct, 3),
                "direction": "favorable" if delta_pct > 0.05 else ("lower" if delta_pct < -0.05 else "neutral"),
            }
        )

    base = sport_medallist_rate if (sport_medallist_rate and sport_medallist_rate > 0) else ref_prob
    relative_ratio = prob / max(base, 1e-4)

    maha = float(eng["MahalanobisDistToMedallist"])
    # Proximity index in [0, 100] decaying smoothly with Mahalanobis distance
    proximity_score = round(float(100.0 * np.exp(-0.35 * (maha**2))), 1)

    return {
        "model_version": bundle["model_version"],
        "winning_family": bundle["winning_family"],
        "calibration_method": bundle["calibration_method"],
        "calibrated_probability": round(prob, 4),
        "cohort_baseline_probability": round(ref_prob, 4),
        "relative_likelihood_index": round(relative_ratio, 3),
        "bmi": round(float(eng["Bmi"]), 2),
        "ponderal_index": round(float(eng["PonderalIndex"]), 2),
        "sport_sex_age_z": round(float(eng["SportSexAgeZ"]), 2),
        "sport_sex_height_z": round(float(eng["SportSexHeightZ"]), 2),
        "sport_sex_weight_z": round(float(eng["SportSexWeightZ"]), 2),
        "mahalanobis_distance": round(maha, 3),
        "medallist_proximity_score": proximity_score,
        "local_attributions": attributions,
    }
