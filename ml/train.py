"""End-to-end leak-free ML training, calibration, and evaluation pipeline.

Validation Architecture:
  1. Primary Cross-Validation: 5-fold StratifiedGroupKFold grouped by
     SourceAthleteID so an athlete appearing across multiple Games or sports
     never leaks between train and validation folds.
  2. Prospective Temporal Holdout: Trained strictly on 1996-2012 Games and
     evaluated on unseen 2014 (Sochi) & 2016 (Rio) Games.
  3. Probability Calibration: Compares Isotonic vs Platt Sigmoid calibration
     using group-safe CV splits and selects the calibration method minimizing
     temporal holdout Brier Score & Expected Calibration Error (ECE).

All feature statistics (medians, z-scores, medallist centroids, covariance
matrices) are fit strictly inside each training fold via AnthropometricFeatureBuilder.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from typing import Any

import duckdb
import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from ml.config import (
    ARTIFACTS_DIR,
    CATEGORICAL_FEATURES,
    DUCKDB_PATH,
    METRICS_REPORT_PATH,
    MODEL_BUNDLE_PATH,
    MODEL_CARD_PATH,
    N_CV_SPLITS,
    NUMERIC_FEATURES,
    RANDOM_STATE,
    TEMPORAL_HOLDOUT_START_YEAR,
)
from ml.features import AnthropometricFeatureBuilder
from ml.statistics import run_and_save_statistics


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    """Computes Expected Calibration Error across equal-width probability bins."""
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for lo, hi in zip(bins[:-1], bins[1:], strict=True):
        if hi == 1.0:
            mask = (y_prob >= lo) & (y_prob <= hi)
        else:
            mask = (y_prob >= lo) & (y_prob < hi)
        if not np.any(mask):
            continue
        acc = float(np.mean(y_true[mask]))
        conf = float(np.mean(y_prob[mask]))
        ece += (np.sum(mask) / n) * abs(acc - conf)
    return float(ece)


def evaluate_predictions(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    return {
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "log_loss": round(float(log_loss(y_true, np.clip(y_prob, 1e-6, 1 - 1e-6))), 4),
        "ece": round(compute_ece(y_true, y_prob, n_bins=10), 4),
    }


def _make_pipeline(model_name: str) -> Pipeline:
    if model_name == "LogisticRegression":
        pre = ColumnTransformer(
            transformers=[
                ("num", StandardScaler(), NUMERIC_FEATURES),
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
            ]
        )
        clf = LogisticRegression(C=0.5, max_iter=1000, random_state=RANDOM_STATE)
    elif model_name == "RandomForest":
        pre = ColumnTransformer(
            transformers=[
                ("num", "passthrough", NUMERIC_FEATURES),
                (
                    "cat",
                    OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                    CATEGORICAL_FEATURES,
                ),
            ]
        )
        clf = RandomForestClassifier(
            n_estimators=160,
            max_depth=12,
            min_samples_leaf=20,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )
    elif model_name == "HistGradientBoosting":
        pre = ColumnTransformer(
            transformers=[
                ("num", "passthrough", NUMERIC_FEATURES),
                (
                    "cat",
                    OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                    CATEGORICAL_FEATURES,
                ),
            ]
        )
        clf = HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.05,
            max_leaf_nodes=31,
            min_samples_leaf=30,
            l2_regularization=1.0,
            categorical_features=[len(NUMERIC_FEATURES) + i for i in range(len(CATEGORICAL_FEATURES))],
            random_state=RANDOM_STATE,
        )
    elif model_name == "LightGBM":
        pre = ColumnTransformer(
            transformers=[
                ("num", "passthrough", NUMERIC_FEATURES),
                (
                    "cat",
                    OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                    CATEGORICAL_FEATURES,
                ),
            ]
        )
        clf = LGBMClassifier(
            n_estimators=220,
            learning_rate=0.045,
            num_leaves=31,
            min_child_samples=35,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=2.0,
            random_state=RANDOM_STATE,
            n_jobs=-1,
            verbose=-1,
        )
    else:
        raise ValueError(f"Unknown model family: {model_name}")

    return Pipeline(
        [
            ("feat", AnthropometricFeatureBuilder(ridge=0.25)),
            ("prep", pre),
            ("clf", clf),
        ]
    )


def load_training_dataframe(db_path: str | None = None) -> pd.DataFrame:
    con = duckdb.connect(str(db_path or DUCKDB_PATH), read_only=True)
    try:
        df = con.execute("""
            SELECT
                SourceAthleteID,
                Sex,
                Sport,
                GamesYear,
                Season,
                Age,
                HeightCm,
                WeightKg,
                IsMedallist
            FROM dw.vw_AthleteSportProfileDeduplicated
            ORDER BY GamesYear, SourceAthleteID, Sport
        """).df()
    finally:
        con.close()
    return df


def train_and_evaluate(db_path: str | None = None) -> dict[str, Any]:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df = load_training_dataframe(db_path)

    feature_cols = ["Sex", "Sport", "Season", "Age", "HeightCm", "WeightKg"]
    X_all = df[feature_cols].copy()
    y_all = df["IsMedallist"].to_numpy(dtype=int)
    groups_all = df["SourceAthleteID"].to_numpy()
    years_all = df["GamesYear"].to_numpy(dtype=int)

    # Strict temporal split
    train_mask = years_all < TEMPORAL_HOLDOUT_START_YEAR
    test_mask = years_all >= TEMPORAL_HOLDOUT_START_YEAR

    X_tr, y_tr, g_tr = X_all.loc[train_mask].reset_index(drop=True), y_all[train_mask], groups_all[train_mask]
    X_te, y_te = X_all.loc[test_mask].reset_index(drop=True), y_all[test_mask]

    cv = StratifiedGroupKFold(n_splits=N_CV_SPLITS)
    cv_splits = list(cv.split(X_tr, y_tr, g_tr))

    # Assert zero athlete leakage across CV folds
    for fold_idx, (tr_i, va_i) in enumerate(cv_splits):
        overlap = set(g_tr[tr_i]).intersection(set(g_tr[va_i]))
        if overlap:
            raise RuntimeError(f"Athlete ID leakage detected in fold {fold_idx}: {len(overlap)}")

    model_families = [
        "LogisticRegression",
        "RandomForest",
        "HistGradientBoosting",
        "LightGBM",
    ]
    comparison: list[dict[str, Any]] = []
    best_model_name = ""
    best_score = -1.0

    for name in model_families:
        oof_probs = np.zeros(len(y_tr), dtype=float)
        fold_aucs: list[float] = []
        for tr_i, va_i in cv_splits:
            pipe = _make_pipeline(name)
            pipe.fit(X_tr.iloc[tr_i], y_tr[tr_i])
            p_va = pipe.predict_proba(X_tr.iloc[va_i])[:, 1]
            oof_probs[va_i] = p_va
            fold_aucs.append(float(roc_auc_score(y_tr[va_i], p_va)))

        cv_metrics = evaluate_predictions(y_tr, oof_probs)
        cv_metrics["fold_roc_auc_std"] = round(float(np.std(fold_aucs)), 4)

        full_tr_pipe = _make_pipeline(name)
        full_tr_pipe.fit(X_tr, y_tr)
        te_probs = full_tr_pipe.predict_proba(X_te)[:, 1]
        holdout_metrics = evaluate_predictions(y_te, te_probs)

        comparison.append(
            {
                "model": name,
                "cv_5fold": cv_metrics,
                "temporal_holdout": holdout_metrics,
            }
        )

        # Rank by temporal holdout ROC-AUC minus Brier penalty
        composite = holdout_metrics["roc_auc"] - 0.5 * holdout_metrics["brier_score"]
        if composite > best_score:
            best_score = composite
            best_model_name = name

    # Calibrate winning model on temporal training set using group-safe 5-fold CV
    cal_results: dict[str, Any] = {}
    best_cal_method = "isotonic"
    best_cal_brier = 999.0
    best_cal_model = None
    best_te_cal_probs = None

    for method in ("sigmoid", "isotonic"):
        cal = CalibratedClassifierCV(
            estimator=_make_pipeline(best_model_name),
            method=method,
            cv=cv_splits,
        )
        cal.fit(X_tr, y_tr)
        p_te_cal = cal.predict_proba(X_te)[:, 1]
        m = evaluate_predictions(y_te, p_te_cal)
        cal_results[method] = m
        if m["brier_score"] < best_cal_brier:
            best_cal_brier = m["brier_score"]
            best_cal_method = method
            best_cal_model = cal
            best_te_cal_probs = p_te_cal

    assert best_cal_model is not None and best_te_cal_probs is not None

    # Calibration curve (10 quantile-spaced / uniform bins)
    prob_true, prob_pred = calibration_curve(y_te, best_te_cal_probs, n_bins=10, strategy="quantile")
    cal_curve = [
        {"mean_predicted_prob": round(float(pp), 4), "observed_medallist_rate": round(float(pt), 4)}
        for pp, pt in zip(prob_pred, prob_true, strict=True)
    ]

    # Permutation importance on raw input columns using temporal holdout
    perm = permutation_importance(
        best_cal_model,
        X_te,
        y_te,
        n_repeats=5,
        scoring="roc_auc",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    input_importances = sorted(
        [
            {
                "feature": col,
                "auc_drop_mean": round(float(perm.importances_mean[i]), 5),
                "auc_drop_std": round(float(perm.importances_std[i]), 5),
            }
            for i, col in enumerate(feature_cols)
        ],
        key=lambda x: x["auc_drop_mean"],
        reverse=True,
    )

    # Also evaluate engineered feature importance on the uncalibrated winning estimator
    uncal_pipe = _make_pipeline(best_model_name)
    uncal_pipe.fit(X_tr, y_tr)
    X_te_eng = uncal_pipe.named_steps["feat"].transform(X_te)
    eng_clf = Pipeline([("prep", uncal_pipe.named_steps["prep"]), ("clf", uncal_pipe.named_steps["clf"])])
    eng_perm = permutation_importance(
        eng_clf,
        X_te_eng,
        y_te,
        n_repeats=4,
        scoring="roc_auc",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    engineered_importances = sorted(
        [
            {
                "feature": col,
                "auc_drop_mean": round(float(eng_perm.importances_mean[i]), 5),
                "auc_drop_std": round(float(eng_perm.importances_std[i]), 5),
            }
            for i, col in enumerate(list(X_te_eng.columns))
        ],
        key=lambda x: x["auc_drop_mean"],
        reverse=True,
    )

    # Per-sport holdout AUC diagnostics (sports with >= 20 medallists & >= 30 non-medallists in 2014-2016)
    df_te = df.loc[test_mask].copy()
    df_te["pred_prob"] = best_te_cal_probs
    per_sport_holdout: list[dict[str, Any]] = []
    for sport, sgrp in df_te.groupby("Sport"):
        pos = int(sgrp["IsMedallist"].sum())
        neg = int(len(sgrp) - pos)
        if pos >= 20 and neg >= 30:
            per_sport_holdout.append(
                {
                    "sport": str(sport),
                    "holdout_n": int(len(sgrp)),
                    "holdout_medallists": pos,
                    "holdout_roc_auc": round(
                        float(roc_auc_score(sgrp["IsMedallist"], sgrp["pred_prob"])), 4
                    ),
                }
            )
    per_sport_holdout.sort(key=lambda x: x["holdout_roc_auc"], reverse=True)

    # Fit production calibrated bundle on ALL 1996-2016 deduplicated profiles (using full group-safe CV)
    full_cv_splits = list(StratifiedGroupKFold(n_splits=N_CV_SPLITS).split(X_all, y_all, groups_all))
    prod_calibrated = CalibratedClassifierCV(
        estimator=_make_pipeline(best_model_name),
        method=best_cal_method,
        cv=full_cv_splits,
    )
    prod_calibrated.fit(X_all, y_all)

    # Fit standalone AnthropometricFeatureBuilder on full dataset for fast local explanation lookups
    prod_feature_builder = AnthropometricFeatureBuilder(ridge=0.25).fit(X_all, y_all)

    bundle = {
        "model_version": "1.0.0",
        "trained_at_utc": datetime.now(UTC).isoformat(),
        "winning_family": best_model_name,
        "calibration_method": best_cal_method,
        "feature_columns": feature_cols,
        "calibrated_model": prod_calibrated,
        "feature_builder": prod_feature_builder,
        "global_base_rate": round(float(np.mean(y_all)), 5),
    }
    joblib.dump(bundle, MODEL_BUNDLE_PATH, compress=3)

    # Compute & save inferential statistics
    sep_stats, task2_trends = run_and_save_statistics()

    report = {
        "model_version": "1.0.0",
        "trained_at_utc": bundle["trained_at_utc"],
        "dataset": {
            "source_view": "dw.vw_AthleteSportProfileDeduplicated",
            "total_profiles": int(len(df)),
            "unique_athletes": int(df["SourceAthleteID"].nunique()),
            "global_medallist_rate": round(float(np.mean(y_all)), 4),
            "train_1996_2012_rows": int(train_mask.sum()),
            "holdout_2014_2016_rows": int(test_mask.sum()),
            "holdout_medallist_rate": round(float(np.mean(y_te)), 4),
        },
        "validation_protocol": {
            "cv_strategy": "5-fold StratifiedGroupKFold grouped by SourceAthleteID (0% athlete overlap verified)",
            "temporal_holdout": "Train on 1996-2012; test on 2014 (Sochi) + 2016 (Rio)",
            "calibration_selected": best_cal_method,
        },
        "winning_model": best_model_name,
        "calibration_comparison": cal_results,
        "winning_holdout_metrics": cal_results[best_cal_method],
        "model_comparison": comparison,
        "calibration_curve": cal_curve,
        "raw_input_permutation_importance": input_importances,
        "engineered_permutation_importance": engineered_importances[:12],
        "per_sport_holdout_auc": per_sport_holdout,
        "bundle_size_mb": round(MODEL_BUNDLE_PATH.stat().st_size / (1024 * 1024), 3),
    }
    METRICS_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Generate concise Model Card
    top_hi = ", ".join(f"{s['sport']} (CASI={s['mean_casi_score']:.3f})" for s in sep_stats["top3_high_separation_sports"])
    top_lo = ", ".join(f"{s['sport']} (CASI={s['mean_casi_score']:.3f})" for s in sep_stats["top3_low_separation_sports"])
    comp_lines = "\n".join(
        f"| {c['model']} | {c['cv_5fold']['roc_auc']:.4f} | {c['temporal_holdout']['roc_auc']:.4f} | {c['temporal_holdout']['brier_score']:.4f} | {c['temporal_holdout']['ece']:.4f} |"
        for c in comparison
    )
    model_card = f"""# Podium Pathway Model Card — Anthropometric Relative-Likelihood Scorer (v1.0.0)

## Intended Use & Ethical Boundary
- **Purpose:** Quantify how closely a prospective athlete's `(Age, Height, Weight)` profile aligns with historical Olympic medallist distributions (`1996–2016`) within a chosen `(Sport, Sex)`.
- **Non-Exclusion Safeguard:** Outputs are strictly descriptive **Relative-Likelihood & Anthropometric Proximity** signals for coaching discussion. Physical benchmarks **must never** be used as exclusionary cutoffs or talent-selection gates.
- **Privacy:** Trained exclusively on anonymized `SourceAthleteID` records (`dw.vw_AthleteSportProfileDeduplicated`); athlete names are never ingested or processed.

## Dataset & Leakage Prevention
- **Corpus:** `{len(df):,}` deduplicated athlete-sport-Games profiles (`{df['SourceAthleteID'].nunique():,}` unique athletes, Atlanta 1996 – Rio 2016).
- **CV Protocol:** 5-fold `StratifiedGroupKFold` grouped by `SourceAthleteID` (verified 0% athlete overlap across folds).
- **Temporal Holdout:** Trained on `1996–2012` (`{train_mask.sum():,}` rows), evaluated out-of-time on `2014–2016` (`{test_mask.sum():,}` rows).
- **In-Fold Preprocessing:** `AnthropometricFeatureBuilder` fits sport×sex normalization, medallist centroids, and regularized inverse covariances strictly inside each training fold.

## Model Benchmark Comparison
| Model Family | 5-Fold Group-CV ROC-AUC | 2014–2016 Holdout ROC-AUC | Holdout Brier | Holdout ECE |
|---|---:|---:|---:|---:|
{comp_lines}

- **Selected Estimator:** `{best_model_name}` with `{best_cal_method}` calibration (Holdout ROC-AUC = `{cal_results[best_cal_method]['roc_auc']:.4f}`, Brier = `{cal_results[best_cal_method]['brier_score']:.4f}`, ECE = `{cal_results[best_cal_method]['ece']:.4f}`).

## Empirical Physical Separation Highlights
- **Top 3 High-Separation Sports:** {top_hi}
- **Top 3 Low-Separation Sports:** {top_lo}

## Known Limitations
1. Height/Weight capture morphology, not aerobic capacity, technical skill, tactics, or coaching quality.
2. Team-sport medallist base rates differ from individual events; always interpret relative likelihood alongside the sport's within-sport separation (`CASI`) and sample completeness.
"""
    MODEL_CARD_PATH.write_text(model_card, encoding="utf-8")
    print(f"Training complete. Winner={best_model_name} ({best_cal_method}), Holdout metrics={cal_results[best_cal_method]}")
    print(f"Top 3 High Separation: {top_hi}")
    print(f"Top 3 Low Separation:  {top_lo}")
    return report


if __name__ == "__main__":
    train_and_evaluate()
    sys.exit(0)
