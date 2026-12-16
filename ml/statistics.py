"""Inferential statistical engine for Task 1 physical separation & Task 2 trends.

Computes:
  1. Sport x Sex physical separation between Medallists and Non-medallists:
     - Mann-Whitney U test + Benjamini-Hochberg FDR q-values
     - Cliff's delta (non-parametric effect size) + bootstrap 95% CIs
     - Cohen's d (parametric effect size) + bootstrap 95% CIs
     - Within-sport 5-fold StratifiedGroupKFold ROC-AUC using (Age, Height, Weight)
     - Composite Anthropometric Separation Index (CASI) identifying Top 3 High
       vs Top 3 Low separation sports.
  2. Task 2 longitudinal trend tests (OLS slope, R^2, p-value, Kendall's tau) for
     gender parity, medal concentration (HHI, Top-5 share), and openness.
"""

from __future__ import annotations

import json
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.config import (
    ARTIFACTS_DIR,
    BOOTSTRAP_RESAMPLES,
    DUCKDB_PATH,
    MIN_RELIABLE_SAMPLE,
    N_CV_SPLITS,
    RANDOM_STATE,
    SPORT_SEPARATION_PATH,
    TASK2_TRENDS_PATH,
)


def cliffs_delta_from_u(u_stat: float, n1: int, n2: int) -> float:
    """Computes Cliff's delta in [-1, 1] directly from Mann-Whitney U statistic."""
    return float((2.0 * u_stat / (n1 * n2)) - 1.0)


def cohens_d(x1: np.ndarray, x2: np.ndarray) -> float:
    """Computes pooled-SD Cohen's d."""
    n1, n2 = len(x1), len(x2)
    if n1 < 2 or n2 < 2:
        return 0.0
    s1 = np.var(x1, ddof=1)
    s2 = np.var(x2, ddof=1)
    pooled = np.sqrt(((n1 - 1) * s1 + (n2 - 1) * s2) / (n1 + n2 - 2))
    if pooled < 1e-9:
        return 0.0
    return float((np.mean(x1) - np.mean(x2)) / pooled)


def bootstrap_cliffs_delta_ci(
    x1: np.ndarray,
    x2: np.ndarray,
    n_resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = RANDOM_STATE,
) -> tuple[float, float]:
    """Computes percentile 95% bootstrap CI for Cliff's delta."""
    rng = np.random.default_rng(seed)
    n1, n2 = len(x1), len(x2)
    deltas = np.empty(n_resamples, dtype=float)
    for b in range(n_resamples):
        s1 = rng.choice(x1, size=n1, replace=True)
        s2 = rng.choice(x2, size=n2, replace=True)
        u_res = stats.mannwhitneyu(s1, s2, alternative="two-sided", method="asymptotic").statistic
        deltas[b] = cliffs_delta_from_u(float(u_res), n1, n2)
    lo, hi = np.percentile(deltas, [2.5, 97.5])
    return round(float(lo), 4), round(float(hi), 4)


def _within_sport_cv_auc(df_cohort: pd.DataFrame) -> float:
    """5-fold Athlete-Group CV ROC-AUC using strictly physical features."""
    sub = df_cohort[["SourceAthleteID", "Age", "HeightCm", "WeightKg", "IsMedallist"]].copy()
    sub["Bmi"] = sub["WeightKg"] / ((sub["HeightCm"] / 100.0) ** 2)
    y = sub["IsMedallist"].to_numpy(dtype=int)
    groups = sub["SourceAthleteID"].to_numpy()
    X = sub[["Age", "HeightCm", "WeightKg", "Bmi"]].to_numpy(dtype=float)

    if y.sum() < 15 or (len(y) - y.sum()) < 15 or len(np.unique(groups)) < N_CV_SPLITS:
        return 0.5

    cv = StratifiedGroupKFold(n_splits=N_CV_SPLITS)
    oof_preds = np.full(len(y), np.nan, dtype=float)
    pipe = Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=0.5, max_iter=500, random_state=RANDOM_STATE)),
        ]
    )
    for tr_idx, va_idx in cv.split(X, y, groups):
        if y[tr_idx].sum() < 2 or y[va_idx].sum() < 1:
            continue
        pipe.fit(X[tr_idx], y[tr_idx])
        oof_preds[va_idx] = pipe.predict_proba(X[va_idx])[:, 1]

    valid = ~np.isnan(oof_preds)
    if valid.sum() < 20 or len(np.unique(y[valid])) < 2:
        return 0.5
    return float(roc_auc_score(y[valid], oof_preds[valid]))


def compute_sport_separation(db_path: str | None = None) -> dict[str, Any]:
    """Computes effect sizes, BH-FDR q-values, and Top 3 high/low separation sports."""
    con = duckdb.connect(str(db_path or DUCKDB_PATH), read_only=True)
    try:
        df = con.execute("""
            SELECT SourceAthleteID, Sex, Sport, GamesYear, Season,
                   Age, HeightCm, WeightKg, Bmi, IsMedallist
            FROM dw.vw_AthleteSportProfileDeduplicated
        """).df()
    finally:
        con.close()

    rows: list[dict[str, Any]] = []
    for (sport, sex), grp in df.groupby(["Sport", "Sex"]):
        med = grp[grp["IsMedallist"] == 1]
        non = grp[grp["IsMedallist"] == 0]
        if len(med) < MIN_RELIABLE_SAMPLE or len(non) < MIN_RELIABLE_SAMPLE:
            continue

        # Require >= 30 non-null height & weight observations in each cohort for reliable biometrics
        ht_med = med["HeightCm"].dropna().to_numpy(dtype=float)
        ht_non = non["HeightCm"].dropna().to_numpy(dtype=float)
        wt_med = med["WeightKg"].dropna().to_numpy(dtype=float)
        wt_non = non["WeightKg"].dropna().to_numpy(dtype=float)
        age_med = med["Age"].dropna().to_numpy(dtype=float)
        age_non = non["Age"].dropna().to_numpy(dtype=float)
        bmi_med = med["Bmi"].dropna().to_numpy(dtype=float)
        bmi_non = non["Bmi"].dropna().to_numpy(dtype=float)

        if min(len(ht_med), len(ht_non), len(wt_med), len(wt_non)) < MIN_RELIABLE_SAMPLE:
            continue

        metric_stats: dict[str, dict[str, Any]] = {}
        for key, a, b in [
            ("age", age_med, age_non),
            ("height", ht_med, ht_non),
            ("weight", wt_med, wt_non),
            ("bmi", bmi_med, bmi_non),
        ]:
            u_res = stats.mannwhitneyu(a, b, alternative="two-sided", method="asymptotic")
            delta = cliffs_delta_from_u(float(u_res.statistic), len(a), len(b))
            d_val = cohens_d(a, b)
            ci_lo, ci_hi = bootstrap_cliffs_delta_ci(a, b)
            metric_stats[key] = {
                "medallist_median": round(float(np.median(a)), 2),
                "non_medallist_median": round(float(np.median(b)), 2),
                "median_diff": round(float(np.median(a) - np.median(b)), 2),
                "cliffs_delta": round(delta, 4),
                "cliffs_delta_ci95": [ci_lo, ci_hi],
                "cohens_d": round(d_val, 4),
                "p_value": float(u_res.pvalue),
            }

        cv_auc = _within_sport_cv_auc(grp)
        max_abs_delta = max(
            abs(metric_stats["height"]["cliffs_delta"]),
            abs(metric_stats["weight"]["cliffs_delta"]),
            abs(metric_stats["age"]["cliffs_delta"]),
            abs(metric_stats["bmi"]["cliffs_delta"]),
        )
        # Composite Anthropometric Separation Index: combines multivariate CV separability + peak univariate Cliff's |delta|
        casi = 0.6 * max((cv_auc - 0.5) * 2.0, 0.0) + 0.4 * max_abs_delta

        completeness = round(
            float(
                100.0
                * grp[["Age", "HeightCm", "WeightKg"]].notna().all(axis=1).sum()
                / len(grp)
            ),
            2,
        )

        rows.append(
            {
                "sport": str(sport),
                "sex": str(sex),
                "medallist_n": int(len(med)),
                "non_medallist_n": int(len(non)),
                "completeness_pct": completeness,
                "within_sport_cv_auc": round(cv_auc, 4),
                "max_abs_cliffs_delta": round(max_abs_delta, 4),
                "casi_score": round(float(casi), 4),
                "metrics": metric_stats,
            }
        )

    # Benjamini-Hochberg FDR correction across cohorts for Height, Weight, Age, BMI
    for key in ("age", "height", "weight", "bmi"):
        pvals = np.array([r["metrics"][key]["p_value"] for r in rows], dtype=float)
        qvals = stats.false_discovery_control(pvals, method="bh")
        for r, q in zip(rows, qvals, strict=True):
            r["metrics"][key]["fdr_q_value"] = float(q)
            r["metrics"][key]["significant_fdr_05"] = bool(q < 0.05)

    rows.sort(key=lambda x: x["casi_score"], reverse=True)

    # Sport-level rollup (mean CASI across qualified sexes, requiring clean completeness >= 85%)
    sport_rollup: list[dict[str, Any]] = []
    by_sport: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_sport.setdefault(r["sport"], []).append(r)

    for sport, cohorts in by_sport.items():
        # Evaluate sports represented cleanly across cohorts
        mean_casi = float(np.mean([c["casi_score"] for c in cohorts]))
        mean_auc = float(np.mean([c["within_sport_cv_auc"] for c in cohorts]))
        max_delta = float(np.max([c["max_abs_cliffs_delta"] for c in cohorts]))
        min_comp = float(np.min([c["completeness_pct"] for c in cohorts]))
        total_med_n = int(sum(c["medallist_n"] for c in cohorts))
        sport_rollup.append(
            {
                "sport": sport,
                "cohort_count": len(cohorts),
                "total_medallist_n": total_med_n,
                "min_completeness_pct": round(min_comp, 2),
                "mean_casi_score": round(mean_casi, 4),
                "mean_cv_auc": round(mean_auc, 4),
                "max_abs_cliffs_delta": round(max_delta, 4),
                "cohorts": cohorts,
            }
        )

    sport_rollup.sort(key=lambda x: x["mean_casi_score"], reverse=True)

    # Top 3 high-separation and Top 3 low-separation sports (requiring >= 85% completeness so findings aren't missingness artifacts)
    eligible_sports = [s for s in sport_rollup if s["min_completeness_pct"] >= 85.0]
    top3_high = eligible_sports[:3]
    top3_low = list(reversed(eligible_sports[-3:]))

    payload = {
        "methodology": {
            "sample_threshold": f"N >= {MIN_RELIABLE_SAMPLE} in both Medallist and Non-medallist cohorts",
            "tests": "Two-sided Mann-Whitney U with Benjamini-Hochberg FDR, Cliff's delta (400-resample 95% bootstrap CI), Cohen's d, and 5-fold Athlete-Group CV ROC-AUC",
            "casi_definition": "CASI = 0.6 * max(0, 2*(WithinSport_CV_AUC - 0.5)) + 0.4 * max(|Cliff_delta|)",
        },
        "total_qualified_cohorts": len(rows),
        "total_qualified_sports": len(sport_rollup),
        "top3_high_separation_sports": top3_high,
        "top3_low_separation_sports": top3_low,
        "cohorts": rows,
        "sports": sport_rollup,
    }
    return payload


def _linear_and_kendall(years: np.ndarray, values: np.ndarray) -> dict[str, Any]:
    if len(years) < 3:
        return {"slope_per_year": 0.0, "r_squared": 0.0, "ols_p_value": 1.0, "kendall_tau": 0.0, "kendall_p_value": 1.0}
    reg = stats.linregress(years, values)
    tau_res = stats.kendalltau(years, values)
    return {
        "start_value": round(float(values[0]), 3),
        "end_value": round(float(values[-1]), 3),
        "net_change": round(float(values[-1] - values[0]), 3),
        "slope_per_year": round(float(reg.slope), 4),
        "slope_per_olympiad": round(float(reg.slope * 4.0), 4),
        "r_squared": round(float(reg.rvalue**2), 4),
        "ols_p_value": round(float(reg.pvalue), 4),
        "kendall_tau": round(float(tau_res.statistic), 4),
        "kendall_p_value": round(float(tau_res.pvalue), 4),
    }


def compute_task2_trends(db_path: str | None = None) -> dict[str, Any]:
    """Computes statistical trend slopes & Kendall tau for Task 2 parity and concentration."""
    con = duckdb.connect(str(db_path or DUCKDB_PATH), read_only=True)
    try:
        parity_df = con.execute("""
            SELECT
                g.Season,
                g.GamesYear,
                g.GamesName,
                SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) AS WomenEntered,
                COUNT(*) AS TotalEntered,
                100.0 * SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) / COUNT(*) AS WomenSharePct,
                COUNT(DISTINCT CASE WHEN a.Sex = 'F' THEN f.EventKey END) AS WomenEventsOpen,
                COUNT(DISTINCT CASE WHEN a.Sex = 'M' THEN f.EventKey END) AS MenEventsOpen
            FROM dw.FactResult f
            JOIN dw.DimGames   g ON f.GamesKey = g.GamesKey
            JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
            GROUP BY g.Season, g.GamesYear, g.GamesName
            ORDER BY g.Season, g.GamesYear
        """).df()

        conc_df = con.execute("""
            WITH Participating AS (
                SELECT g.Season, g.GamesYear, g.GamesName, COUNT(DISTINCT f.NOCKey) AS ParticipatingNOCs
                FROM dw.FactResult f
                JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
                GROUP BY g.Season, g.GamesYear, g.GamesName
            ),
            MedalsAll AS (
                SELECT m.Season, m.GamesYear, m.NOCKey, COUNT(*) AS MedalCnt
                FROM dw.vw_TeamDeduplicatedMedals m
                GROUP BY m.Season, m.GamesYear, m.NOCKey
            ),
            MedalsGold AS (
                SELECT m.Season, m.GamesYear, m.NOCKey, COUNT(*) AS MedalCnt
                FROM dw.vw_TeamDeduplicatedMedals m
                WHERE m.MedalType = 'Gold'
                GROUP BY m.Season, m.GamesYear, m.NOCKey
            )
            SELECT 'ALL' AS MedalScope, p.Season, p.GamesYear, p.GamesName, p.ParticipatingNOCs,
                   COUNT(m.NOCKey) AS MedallingNOCs,
                   SUM(m.MedalCnt) AS TotalMedals,
                   SUM(CASE WHEN r.rk <= 5 THEN r.MedalCnt ELSE 0 END) * 100.0 / SUM(m.MedalCnt) AS Top5SharePct,
                   SUM(POWER(100.0 * m.MedalCnt / tot.TotalM, 2)) AS HHI_10000
            FROM Participating p
            JOIN MedalsAll m ON p.Season = m.Season AND p.GamesYear = m.GamesYear
            JOIN (SELECT Season, GamesYear, SUM(MedalCnt) AS TotalM FROM MedalsAll GROUP BY Season, GamesYear) tot
              ON p.Season = tot.Season AND p.GamesYear = tot.GamesYear
            JOIN (
                SELECT Season, GamesYear, NOCKey, MedalCnt,
                       ROW_NUMBER() OVER (PARTITION BY Season, GamesYear ORDER BY MedalCnt DESC, NOCKey) AS rk
                FROM MedalsAll
            ) r ON m.Season = r.Season AND m.GamesYear = r.GamesYear AND m.NOCKey = r.NOCKey
            GROUP BY p.Season, p.GamesYear, p.GamesName, p.ParticipatingNOCs
            UNION ALL
            SELECT 'GOLD' AS MedalScope, p.Season, p.GamesYear, p.GamesName, p.ParticipatingNOCs,
                   COUNT(m.NOCKey) AS MedallingNOCs,
                   SUM(m.MedalCnt) AS TotalMedals,
                   SUM(CASE WHEN r.rk <= 5 THEN r.MedalCnt ELSE 0 END) * 100.0 / SUM(m.MedalCnt) AS Top5SharePct,
                   SUM(POWER(100.0 * m.MedalCnt / tot.TotalM, 2)) AS HHI_10000
            FROM Participating p
            JOIN MedalsGold m ON p.Season = m.Season AND p.GamesYear = m.GamesYear
            JOIN (SELECT Season, GamesYear, SUM(MedalCnt) AS TotalM FROM MedalsGold GROUP BY Season, GamesYear) tot
              ON p.Season = tot.Season AND p.GamesYear = tot.GamesYear
            JOIN (
                SELECT Season, GamesYear, NOCKey, MedalCnt,
                       ROW_NUMBER() OVER (PARTITION BY Season, GamesYear ORDER BY MedalCnt DESC, NOCKey) AS rk
                FROM MedalsGold
            ) r ON m.Season = r.Season AND m.GamesYear = r.GamesYear AND m.NOCKey = r.NOCKey
            GROUP BY p.Season, p.GamesYear, p.GamesName, p.ParticipatingNOCs
            ORDER BY MedalScope, Season, GamesYear
        """).df()
    finally:
        con.close()

    conc_df["NOCMedalConversionPct"] = 100.0 * conc_df["MedallingNOCs"] / conc_df["ParticipatingNOCs"]

    trends: dict[str, Any] = {"parity": {}, "concentration": {}}
    for season, grp in parity_df.groupby("Season"):
        yrs = grp["GamesYear"].to_numpy(dtype=float)
        trends["parity"][str(season)] = {
            "women_share_pct": _linear_and_kendall(yrs, grp["WomenSharePct"].to_numpy(dtype=float)),
            "women_events_open": _linear_and_kendall(yrs, grp["WomenEventsOpen"].to_numpy(dtype=float)),
            "series": grp.to_dict(orient="records"),
        }

    for (scope, season), grp in conc_df.groupby(["MedalScope", "Season"]):
        yrs = grp["GamesYear"].to_numpy(dtype=float)
        trends["concentration"][f"{season}_{scope}"] = {
            "hhi_10000": _linear_and_kendall(yrs, grp["HHI_10000"].to_numpy(dtype=float)),
            "top5_share_pct": _linear_and_kendall(yrs, grp["Top5SharePct"].to_numpy(dtype=float)),
            "medalling_nocs": _linear_and_kendall(yrs, grp["MedallingNOCs"].to_numpy(dtype=float)),
            "noc_conversion_pct": _linear_and_kendall(yrs, grp["NOCMedalConversionPct"].to_numpy(dtype=float)),
            "series": grp.to_dict(orient="records"),
        }
    return trends


def run_and_save_statistics() -> tuple[dict[str, Any], dict[str, Any]]:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    sep = compute_sport_separation()
    tr = compute_task2_trends()
    SPORT_SEPARATION_PATH.write_text(json.dumps(sep, indent=2), encoding="utf-8")
    TASK2_TRENDS_PATH.write_text(json.dumps(tr, indent=2), encoding="utf-8")
    return sep, tr
