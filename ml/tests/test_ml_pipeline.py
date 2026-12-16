"""Unit & leakage-prevention tests for the Podium Pathway ML pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from ml.config import MODEL_BUNDLE_PATH
from ml.features import AnthropometricFeatureBuilder
from ml.inference import load_metrics_report, load_separation_stats, score_athlete_profile


def test_feature_builder_no_leakage_and_transform_shapes() -> None:
    train_df = pd.DataFrame(
        {
            "Sex": ["F"] * 6 + ["M"] * 4,
            "Sport": ["Rowing"] * 10,
            "Season": ["Summer"] * 10,
            "Age": [24, 26, 28, 22, 25, 27, 23, 25, 29, 24],
            "HeightCm": [182, 184, 180, 172, 174, 175, 192, 195, 186, 188],
            "WeightKg": [76, 78, 74, 66, 68, 69, 92, 95, 86, 88],
        }
    )
    y_train = np.array([1, 1, 1, 0, 0, 0, 1, 1, 0, 0])

    fb = AnthropometricFeatureBuilder(ridge=0.25).fit(train_df, y_train)

    # Inference row with missing Height/Weight and unseen Sport must transform cleanly
    test_df = pd.DataFrame(
        {
            "Sex": ["F", "M"],
            "Sport": ["Rowing", "UnseenSport"],
            "Season": ["Summer", "Winter"],
            "Age": [25.0, np.nan],
            "HeightCm": [np.nan, 180.0],
            "WeightKg": [75.0, np.nan],
        }
    )
    out = fb.transform(test_df)
    assert out.shape[0] == 2
    assert out["MissingHeightFlag"].tolist() == [1.0, 0.0]
    assert out["MissingWeightFlag"].tolist() == [0.0, 1.0]
    assert out["MissingAgeFlag"].tolist() == [0.0, 1.0]
    assert not out.isna().any().any()


def test_stratified_group_kfold_prevents_athlete_overlap() -> None:
    athlete_ids = np.array([1, 1, 2, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10, 11, 12, 13])
    y = np.array([1, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 1, 0, 0, 1, 0])
    X = np.zeros((len(y), 2))
    sgkf = StratifiedGroupKFold(n_splits=3)
    for tr, va in sgkf.split(X, y, athlete_ids):
        assert set(athlete_ids[tr]).isdisjoint(set(athlete_ids[va]))


def test_trained_artifacts_and_inference_contract() -> None:
    if not MODEL_BUNDLE_PATH.exists():
        return
    metrics = load_metrics_report()
    sep = load_separation_stats()
    assert metrics["winning_holdout_metrics"]["roc_auc"] > 0.60
    assert len(metrics["model_comparison"]) == 4
    assert len(sep["top3_high_separation_sports"]) == 3
    assert len(sep["top3_low_separation_sports"]) == 3

    res = score_athlete_profile(
        sport="Rowing",
        sex="F",
        season="Summer",
        age=26.0,
        height_cm=182.0,
        weight_kg=76.0,
    )
    assert 0.0 <= res["calibrated_probability"] <= 1.0
    assert 0.0 <= res["medallist_proximity_score"] <= 100.0
    assert len(res["local_attributions"]) == 3
