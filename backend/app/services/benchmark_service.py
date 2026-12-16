"""Service layer for Task 1 athlete profile benchmarking, KDE curves, and ML scoring."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.stats import gaussian_kde

from backend.app.domain.constants import (
    ETHICAL_NON_EXCLUSION_NOTICE,
    MIN_CAUTION_SAMPLE,
    MIN_RELIABLE_SAMPLE,
)
from backend.app.domain.schemas import (
    BenchmarkSummaryResponse,
    CohortQuantiles,
    DistributionCurvePoint,
    MLScoreResult,
    ProfileEvaluateRequest,
    ProfileEvaluateResponse,
    ScatterPoint,
)
from backend.app.repositories.base import AnalyticsRepository
from ml.inference import load_separation_stats, score_athlete_profile


def _build_kde_curve(
    med_vals: np.ndarray,
    non_vals: np.ndarray,
    n_points: int = 44,
) -> list[DistributionCurvePoint]:
    combined = np.concatenate([med_vals, non_vals])
    if len(combined) < 4:
        return []
    lo = float(np.min(combined))
    hi = float(np.max(combined))
    if hi - lo < 1e-4:
        return []
    pad = (hi - lo) * 0.08
    grid = np.linspace(lo - pad, hi + pad, n_points)

    def _density(arr: np.ndarray) -> np.ndarray:
        if len(arr) >= 5 and float(np.std(arr)) > 1e-4:
            try:
                kde = gaussian_kde(arr)
                return kde(grid)
            except Exception:
                pass
        hist, edges = np.histogram(arr, bins=min(12, max(4, len(arr))), range=(grid[0], grid[-1]), density=True)
        centers = 0.5 * (edges[:-1] + edges[1:])
        return np.interp(grid, centers, hist, left=0.0, right=0.0) if len(arr) > 0 else np.zeros_like(grid)

    d_med = _density(med_vals)
    d_non = _density(non_vals)
    return [
        DistributionCurvePoint(
            x=round(float(x), 2),
            medallist_density=round(float(dm), 5),
            non_medallist_density=round(float(dn), 5),
        )
        for x, dm, dn in zip(grid, d_med, d_non, strict=True)
    ]


class BenchmarkService:
    def __init__(self, repo: AnalyticsRepository) -> None:
        self._repo = repo

    def get_summary(self, sport: str, sex: str) -> BenchmarkSummaryResponse:
        rows = self._repo.get_benchmark_summary(sport, sex)
        cohorts: list[CohortQuantiles] = []
        med_n = 0
        for r in rows:
            if r["CohortGroup"] == "Medallist":
                med_n = int(min(r["HeightSampleSize"], r["WeightSampleSize"], r["AgeSampleSize"]))
            cohorts.append(
                CohortQuantiles(
                    sport=str(r["Sport"]),
                    sex=r["Sex"],
                    cohort_group=r["CohortGroup"],
                    sample_size=int(r["SampleSize"]),
                    age_sample_size=int(r["AgeSampleSize"]),
                    height_sample_size=int(r["HeightSampleSize"]),
                    weight_sample_size=int(r["WeightSampleSize"]),
                    age_completeness_pct=float(r["AgeCompletenessPct"]),
                    height_completeness_pct=float(r["HeightCompletenessPct"]),
                    weight_completeness_pct=float(r["WeightCompletenessPct"]),
                    age_p25=float(r["AgeP25"]) if r["AgeP25"] is not None else None,
                    age_median=float(r["AgeMedian"]) if r["AgeMedian"] is not None else None,
                    age_p75=float(r["AgeP75"]) if r["AgeP75"] is not None else None,
                    height_p25=float(r["HeightP25"]) if r["HeightP25"] is not None else None,
                    height_median=float(r["HeightMedian"]) if r["HeightMedian"] is not None else None,
                    height_p75=float(r["HeightP75"]) if r["HeightP75"] is not None else None,
                    weight_p25=float(r["WeightP25"]) if r["WeightP25"] is not None else None,
                    weight_median=float(r["WeightMedian"]) if r["WeightMedian"] is not None else None,
                    weight_p75=float(r["WeightP75"]) if r["WeightP75"] is not None else None,
                )
            )
        if med_n == 0:
            tier = "No Data (N=0)"
        elif med_n < MIN_CAUTION_SAMPLE:
            tier = "Insufficient (N<15)"
        elif med_n < MIN_RELIABLE_SAMPLE:
            tier = "Caution (15<=N<30)"
        else:
            tier = "Reliable (N>=30)"

        return BenchmarkSummaryResponse(
            sport=sport,
            sex=sex,  # type: ignore[arg-type]
            cohorts=cohorts,
            reliability_tier=tier,
            is_low_sample_size=med_n < MIN_RELIABLE_SAMPLE,
            ethical_notice=ETHICAL_NON_EXCLUSION_NOTICE,
        )

    def evaluate(self, req: ProfileEvaluateRequest) -> ProfileEvaluateResponse:
        row = self._repo.evaluate_profile_benchmark(
            sport=req.sport,
            sex=req.sex,
            from_year=req.from_year,
            to_year=req.to_year,
            age=req.age,
            height_cm=req.height_cm,
            weight_kg=req.weight_kg,
        )
        season = self._repo.get_sport_season(req.sport)
        if season not in ("Summer", "Winter"):
            season = "Summer"

        if not row or int(row["AllParticipantN"]) == 0:
            return ProfileEvaluateResponse(
                sport=req.sport,
                sex=req.sex,
                season=season,  # type: ignore[arg-type]
                from_year=req.from_year,
                to_year=req.to_year,
                input_age=req.age,
                input_height_cm=req.height_cm,
                input_weight_kg=req.weight_kg,
                all_participant_n=0,
                medallist_n=0,
                all_height_completeness_pct=0.0,
                all_weight_completeness_pct=0.0,
                med_height_completeness_pct=0.0,
                med_weight_completeness_pct=0.0,
                age_pct_all=None,
                age_pct_medallist=None,
                height_pct_all=None,
                height_pct_medallist=None,
                weight_pct_all=None,
                weight_pct_medallist=None,
                med_age_p25=None,
                med_age_median=None,
                med_age_p75=None,
                med_height_p25=None,
                med_height_median=None,
                med_height_p75=None,
                med_weight_p25=None,
                med_weight_median=None,
                med_weight_p75=None,
                all_age_p25=None,
                all_age_median=None,
                all_age_p75=None,
                all_height_p25=None,
                all_height_median=None,
                all_height_p75=None,
                all_weight_p25=None,
                all_weight_median=None,
                all_weight_p75=None,
                is_low_sample_size=True,
                reliability_tier="No Data (N=0)",
                empty_result=True,
                empty_message=(
                    f"No athlete records matched {req.sport} ({req.sex}) in "
                    f"{req.from_year}-{req.to_year}. Try broadening the Games year window "
                    "(e.g. Winter sports appear in 1998, 2002, 2006, 2010, 2014)."
                ),
                age_distribution=[],
                height_distribution=[],
                weight_distribution=[],
                scatter_sample=[],
                ml_assessment=None,
                ethical_notice=ETHICAL_NON_EXCLUSION_NOTICE,
            )

        biometrics = self._repo.get_cohort_biometrics(req.sport, req.sex, req.from_year, req.to_year)
        med_age = np.array([float(r["Age"]) for r in biometrics if r["CohortGroup"] == "Medallist" and r["Age"] is not None])
        non_age = np.array([float(r["Age"]) for r in biometrics if r["CohortGroup"] == "Non-medallist" and r["Age"] is not None])
        med_ht = np.array([float(r["HeightCm"]) for r in biometrics if r["CohortGroup"] == "Medallist" and r["HeightCm"] is not None])
        non_ht = np.array([float(r["HeightCm"]) for r in biometrics if r["CohortGroup"] == "Non-medallist" and r["HeightCm"] is not None])
        med_wt = np.array([float(r["WeightKg"]) for r in biometrics if r["CohortGroup"] == "Medallist" and r["WeightKg"] is not None])
        non_wt = np.array([float(r["WeightKg"]) for r in biometrics if r["CohortGroup"] == "Non-medallist" and r["WeightKg"] is not None])

        # Deterministic downsampled scatter points (max 320)
        valid_scatter = [
            r for r in biometrics if r["HeightCm"] is not None and r["WeightKg"] is not None
        ]
        if len(valid_scatter) > 320:
            rng = np.random.default_rng(42)
            idx = rng.choice(len(valid_scatter), size=320, replace=False)
            valid_scatter = [valid_scatter[int(i)] for i in idx]
        scatter_pts = [
            ScatterPoint(
                height_cm=float(r["HeightCm"]),
                weight_kg=float(r["WeightKg"]),
                age=float(r["Age"]) if r["Age"] is not None else None,
                cohort_group=r["CohortGroup"],
            )
            for r in valid_scatter
        ]

        all_n = int(row["AllParticipantN"])
        med_n = int(row["MedallistN"])
        sport_rate = med_n / max(all_n, 1)
        ml_raw = score_athlete_profile(
            sport=req.sport,
            sex=req.sex,
            season=season,
            age=req.age,
            height_cm=req.height_cm,
            weight_kg=req.weight_kg,
            sport_medallist_rate=sport_rate,
        )

        def _f(key: str) -> float | None:
            v = row.get(key)
            return float(v) if v is not None else None

        return ProfileEvaluateResponse(
            sport=str(row["Sport"]),
            sex=row["Sex"],
            season=season,  # type: ignore[arg-type]
            from_year=int(row["FromYear"]),
            to_year=int(row["ToYear"]),
            input_age=float(row["InputAge"]),
            input_height_cm=float(row["InputHeightCm"]),
            input_weight_kg=float(row["InputWeightKg"]),
            all_participant_n=all_n,
            medallist_n=med_n,
            all_height_completeness_pct=_f("AllHeightCompletenessPct"),
            all_weight_completeness_pct=_f("AllWeightCompletenessPct"),
            med_height_completeness_pct=_f("MedHeightCompletenessPct"),
            med_weight_completeness_pct=_f("MedWeightCompletenessPct"),
            age_pct_all=_f("AgePctAll"),
            age_pct_medallist=_f("AgePctMedallist"),
            height_pct_all=_f("HeightPctAll"),
            height_pct_medallist=_f("HeightPctMedallist"),
            weight_pct_all=_f("WeightPctAll"),
            weight_pct_medallist=_f("WeightPctMedallist"),
            med_age_p25=_f("MedAgeP25"),
            med_age_median=_f("MedAgeMedian"),
            med_age_p75=_f("MedAgeP75"),
            med_height_p25=_f("MedHeightP25"),
            med_height_median=_f("MedHeightMedian"),
            med_height_p75=_f("MedHeightP75"),
            med_weight_p25=_f("MedWeightP25"),
            med_weight_median=_f("MedWeightMedian"),
            med_weight_p75=_f("MedWeightP75"),
            all_age_p25=_f("AllAgeP25"),
            all_age_median=_f("AllAgeMedian"),
            all_age_p75=_f("AllAgeP75"),
            all_height_p25=_f("AllHeightP25"),
            all_height_median=_f("AllHeightMedian"),
            all_height_p75=_f("AllHeightP75"),
            all_weight_p25=_f("AllWeightP25"),
            all_weight_median=_f("AllWeightMedian"),
            all_weight_p75=_f("AllWeightP75"),
            is_low_sample_size=bool(row["IsLowSampleSize"]),
            reliability_tier=str(row["ReliabilityTier"]),
            empty_result=False,
            age_distribution=_build_kde_curve(med_age, non_age),
            height_distribution=_build_kde_curve(med_ht, non_ht),
            weight_distribution=_build_kde_curve(med_wt, non_wt),
            scatter_sample=scatter_pts,
            ml_assessment=MLScoreResult(**ml_raw),
            ethical_notice=ETHICAL_NON_EXCLUSION_NOTICE,
        )

    def get_separation_report(self) -> dict[str, Any]:
        return load_separation_stats()
