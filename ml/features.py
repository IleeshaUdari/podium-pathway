"""Leak-free scikit-learn feature engineering for anthropometric benchmarking.

All cohort-level parameters (means, standard deviations, medallist centroids,
covariance matrices, and peak ages) are learned strictly inside `.fit(X, y)` on
training folds and applied deterministically during `.transform(X)`.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from ml.config import CATEGORICAL_FEATURES, NUMERIC_FEATURES


class AnthropometricFeatureBuilder(BaseEstimator, TransformerMixin):
    """Builds sport-normalized anthropometric and proximity features without leakage."""

    def __init__(self, ridge: float = 0.25) -> None:
        self.ridge = ridge

    def fit(self, X: pd.DataFrame, y: np.ndarray | pd.Series | None = None) -> AnthropometricFeatureBuilder:
        df = X.copy()
        df["_target"] = np.asarray(y) if y is not None else 0

        # Global sex-level fallback statistics
        self.global_medians_: dict[str, float] = {
            "Age": float(df["Age"].median()) if df["Age"].notna().any() else 25.0,
            "HeightCm": float(df["HeightCm"].median()) if df["HeightCm"].notna().any() else 175.0,
            "WeightKg": float(df["WeightKg"].median()) if df["WeightKg"].notna().any() else 70.0,
        }
        self.sex_medians_: dict[tuple[str, str], float] = {}
        for sex, grp in df.groupby("Sex"):
            for col in ("Age", "HeightCm", "WeightKg"):
                val = grp[col].median()
                self.sex_medians_[(str(sex), col)] = (
                    float(val) if pd.notna(val) else self.global_medians_[col]
                )

        # Compute derived ratios safely on observed values
        ht_m = df["HeightCm"] / 100.0
        df["_bmi"] = np.where(
            (df["HeightCm"] > 0) & (df["WeightKg"] > 0),
            df["WeightKg"] / (ht_m**2),
            np.nan,
        )
        df["_pi"] = np.where(
            (df["HeightCm"] > 0) & (df["WeightKg"] > 0),
            df["WeightKg"] / (ht_m**3),
            np.nan,
        )

        # Sport x Sex distribution stats (mean, std, median) on ALL training participants
        self.group_stats_: dict[tuple[str, str], dict[str, float]] = {}
        for (sport, sex), grp in df.groupby(["Sport", "Sex"]):
            stats: dict[str, float] = {}
            for src, key in [
                ("Age", "age"),
                ("HeightCm", "ht"),
                ("WeightKg", "wt"),
                ("_bmi", "bmi"),
                ("_pi", "pi"),
            ]:
                med = grp[src].median()
                mean = grp[src].mean()
                std = grp[src].std(ddof=0)
                fallback_med = self.sex_medians_.get(
                    (str(sex), src if src in ("Age", "HeightCm", "WeightKg") else "WeightKg"),
                    23.0 if key == "bmi" else 13.0,
                )
                if key == "bmi" and pd.isna(med):
                    fallback_med = 22.5
                if key == "pi" and pd.isna(med):
                    fallback_med = 12.8
                stats[f"{key}_med"] = float(med) if pd.notna(med) else float(fallback_med)
                stats[f"{key}_mean"] = float(mean) if pd.notna(mean) else stats[f"{key}_med"]
                stats[f"{key}_std"] = float(std) if pd.notna(std) and std > 1e-3 else 1.0

            # Medallist-only centroid + regularized inverse covariance (strictly from y==1 in train!)
            med_grp = grp[grp["_target"] == 1][["Age", "HeightCm", "WeightKg"]].dropna()
            if len(med_grp) >= 5:
                centroid = med_grp.mean().to_numpy(dtype=float)
                cov = np.cov(med_grp.to_numpy(dtype=float), rowvar=False, ddof=1)
                if cov.ndim < 2:
                    cov = np.eye(3)
                diag_scale = np.maximum(np.diag(cov), 1e-2)
                reg_cov = cov + self.ridge * np.diag(diag_scale)
                inv_cov = np.linalg.pinv(reg_cov)
                med_age_peak = float(med_grp["Age"].median())
            else:
                centroid = np.array([stats["age_med"], stats["ht_med"], stats["wt_med"]], dtype=float)
                inv_cov = np.diag(
                    [
                        1.0 / (stats["age_std"] ** 2 + 1.0),
                        1.0 / (stats["ht_std"] ** 2 + 1.0),
                        1.0 / (stats["wt_std"] ** 2 + 1.0),
                    ]
                )
                med_age_peak = stats["age_med"]

            stats["med_age_peak"] = med_age_peak
            self.group_stats_[(str(sport), str(sex))] = stats
            if not hasattr(self, "medallist_models_"):
                self.medallist_models_: dict[tuple[str, str], tuple[np.ndarray, np.ndarray]] = {}
            self.medallist_models_[(str(sport), str(sex))] = (centroid, inv_cov)

        self.feature_names_out_ = list(NUMERIC_FEATURES) + list(CATEGORICAL_FEATURES)
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy().reset_index(drop=True)
        n = len(df)

        missing_age = df["Age"].isna().astype(float).to_numpy()
        missing_ht = df["HeightCm"].isna().astype(float).to_numpy()
        missing_wt = df["WeightKg"].isna().astype(float).to_numpy()

        age_arr = np.empty(n, dtype=float)
        ht_arr = np.empty(n, dtype=float)
        wt_arr = np.empty(n, dtype=float)
        bmi_arr = np.empty(n, dtype=float)
        pi_arr = np.empty(n, dtype=float)
        age_z = np.empty(n, dtype=float)
        ht_z = np.empty(n, dtype=float)
        wt_z = np.empty(n, dtype=float)
        bmi_z = np.empty(n, dtype=float)
        maha_arr = np.empty(n, dtype=float)
        age_peak_diff = np.empty(n, dtype=float)
        age_peak_sq = np.empty(n, dtype=float)

        for i in range(n):
            sport = str(df.at[i, "Sport"])
            sex = str(df.at[i, "Sex"])
            stats = self.group_stats_.get((sport, sex))
            if stats is None:
                # Graceful fallback to sex median if unseen Sport in inference
                age_med = self.sex_medians_.get((sex, "Age"), self.global_medians_["Age"])
                ht_med = self.sex_medians_.get((sex, "HeightCm"), self.global_medians_["HeightCm"])
                wt_med = self.sex_medians_.get((sex, "WeightKg"), self.global_medians_["WeightKg"])
                stats = {
                    "age_med": age_med,
                    "age_mean": age_med,
                    "age_std": 4.5,
                    "ht_med": ht_med,
                    "ht_mean": ht_med,
                    "ht_std": 8.0,
                    "wt_med": wt_med,
                    "wt_mean": wt_med,
                    "wt_std": 10.0,
                    "bmi_med": wt_med / ((ht_med / 100.0) ** 2),
                    "bmi_mean": wt_med / ((ht_med / 100.0) ** 2),
                    "bmi_std": 2.5,
                    "med_age_peak": age_med,
                }
                centroid = np.array([age_med, ht_med, wt_med], dtype=float)
                inv_cov = np.diag([1.0 / 20.0, 1.0 / 64.0, 1.0 / 100.0])
            else:
                centroid, inv_cov = self.medallist_models_[(sport, sex)]

            raw_age = df.at[i, "Age"]
            raw_ht = df.at[i, "HeightCm"]
            raw_wt = df.at[i, "WeightKg"]

            a = float(raw_age) if pd.notna(raw_age) else stats["age_med"]
            h = float(raw_ht) if pd.notna(raw_ht) else stats["ht_med"]
            w = float(raw_wt) if pd.notna(raw_wt) else stats["wt_med"]
            h_m = max(h / 100.0, 0.5)
            bmi = w / (h_m**2)
            pi = w / (h_m**3)

            age_arr[i] = a
            ht_arr[i] = h
            wt_arr[i] = w
            bmi_arr[i] = bmi
            pi_arr[i] = pi

            age_z[i] = (a - stats["age_mean"]) / stats["age_std"]
            ht_z[i] = (h - stats["ht_mean"]) / stats["ht_std"]
            wt_z[i] = (w - stats["wt_mean"]) / stats["wt_std"]
            bmi_z[i] = (bmi - stats["bmi_mean"]) / stats["bmi_std"]

            diff = np.array([a, h, w], dtype=float) - centroid
            maha_arr[i] = float(np.sqrt(max(float(diff @ inv_cov @ diff), 0.0)))

            pk = a - stats["med_age_peak"]
            age_peak_diff[i] = pk
            age_peak_sq[i] = pk**2

        out = pd.DataFrame(
            {
                "Age": age_arr,
                "HeightCm": ht_arr,
                "WeightKg": wt_arr,
                "Bmi": bmi_arr,
                "PonderalIndex": pi_arr,
                "SportSexAgeZ": age_z,
                "SportSexHeightZ": ht_z,
                "SportSexWeightZ": wt_z,
                "SportSexBmiZ": bmi_z,
                "MahalanobisDistToMedallist": maha_arr,
                "AgeVsMedallistPeak": age_peak_diff,
                "AgeVsMedallistPeakSq": age_peak_sq,
                "MissingHeightFlag": missing_ht,
                "MissingWeightFlag": missing_wt,
                "MissingAgeFlag": missing_age,
                "Sex": df["Sex"].astype(str),
                "Season": df["Season"].astype(str),
                "Sport": df["Sport"].astype(str),
            }
        )
        return out

    def get_feature_names_out(self, input_features: Any = None) -> np.ndarray:
        return np.asarray(self.feature_names_out_, dtype=object)
