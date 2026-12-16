# Podium Pathway Model Card — Anthropometric Relative-Likelihood Scorer (v1.0.0)

## Intended Use & Ethical Boundary
- **Purpose:** Quantify how closely a prospective athlete's `(Age, Height, Weight)` profile aligns with historical Olympic medallist distributions (`1996–2016`) within a chosen `(Sport, Sex)`.
- **Non-Exclusion Safeguard:** Outputs are strictly descriptive **Relative-Likelihood & Anthropometric Proximity** signals for coaching discussion. Physical benchmarks **must never** be used as exclusionary cutoffs or talent-selection gates.
- **Privacy:** Trained exclusively on anonymized `SourceAthleteID` records (`dw.vw_AthleteSportProfileDeduplicated`); athlete names are never ingested or processed.

## Dataset & Leakage Prevention
- **Corpus:** `76,514` deduplicated athlete-sport-Games profiles (`53,199` unique athletes, Atlanta 1996 – Rio 2016).
- **CV Protocol:** 5-fold `StratifiedGroupKFold` grouped by `SourceAthleteID` (verified 0% athlete overlap across folds).
- **Temporal Holdout:** Trained on `1996–2012` (`62,583` rows), evaluated out-of-time on `2014–2016` (`13,931` rows).
- **In-Fold Preprocessing:** `AnthropometricFeatureBuilder` fits sport×sex normalization, medallist centroids, and regularized inverse covariances strictly inside each training fold.

## Model Benchmark Comparison
| Model Family | 5-Fold Group-CV ROC-AUC | 2014–2016 Holdout ROC-AUC | Holdout Brier | Holdout ECE |
|---|---:|---:|---:|---:|
| LogisticRegression | 0.6741 | 0.6620 | 0.1339 | 0.0092 |
| RandomForest | 0.6637 | 0.6550 | 0.1341 | 0.0067 |
| HistGradientBoosting | 0.6814 | 0.6682 | 0.1334 | 0.0155 |
| LightGBM | 0.6713 | 0.6662 | 0.1333 | 0.0084 |

- **Selected Estimator:** `HistGradientBoosting` with `sigmoid` calibration (Holdout ROC-AUC = `0.6690`, Brier = `0.1330`, ECE = `0.0062`).

## Empirical Physical Separation Highlights
- **Top 3 High-Separation Sports:** Rhythmic Gymnastics (CASI=0.420), Alpine Skiing (CASI=0.417), Luge (CASI=0.409)
- **Top 3 Low-Separation Sports:** Baseball (CASI=0.011), Judo (CASI=0.033), Weightlifting (CASI=0.045)

## Known Limitations
1. Height/Weight capture morphology, not aerobic capacity, technical skill, tactics, or coaching quality.
2. Team-sport medallist base rates differ from individual events; always interpret relative likelihood alongside the sport's within-sport separation (`CASI`) and sample completeness.
