# Podium Pathway — NOC Athlete Profile Benchmarking, ML Intelligence & Olympic Parity Audit

[![CI](https://img.shields.io/badge/CI-GitHub_Actions-1D4ED8?style=flat-square)](.github/workflows/ci.yml)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-0F172A?style=flat-square)](pyproject.toml)
[![SQL Server](https://img.shields.io/badge/SQL_Server-PodiumPathwayDB-B45309?style=flat-square)](sql/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-0D9488?style=flat-square)](backend/app/main.py)
[![React 19 + TS](https://img.shields.io/badge/Frontend-React_19_+_TypeScript-1D4ED8?style=flat-square)](frontend/)

**Podium Pathway** is an end-to-end Data Science, Data Engineering, and BI platform built for a National Olympic Committee (NOC) performance-planning unit. Covering **Atlanta 1996 through Rio 2016** (`102,643` entries out of `271,116` staged historical records), it delivers:

1. **Task 1 — Athlete Profile Benchmark Engine:** A normalized Microsoft SQL Server Kimball star schema (`PodiumPathwayDB`), T-SQL `PERCENTILE_CONT` views, UDFs, and `dbo.usp_ProfileBenchmark`, paired with a leak-free calibrated `HistGradientBoosting` scorer and inferential separation ranking across 46 qualified sports.
2. **Task 2 — Gender Parity & Medal Concentration Audit:** Team-medal-deduplicated reporting (`rpt.*` stored procedures, schema-validated RDL 2016 paginated reports with cascading parameters & drill-through, greyscale-safe charts) and an interactive React + TypeScript analytics console.

---

## System Architecture

```mermaid
flowchart LR
    CSV["Figshare CSVs<br/>271,116 Rows"] --> STG["SQL Server [stg]<br/>RawAthleteEvents & NOC"]
    STG --> DQ["SQL Server [dq]<br/>10 Audit Rules & Missingness"]
    STG --> DW["SQL Server [dw]<br/>Star Schema (1996–2016)<br/>102,643 FactResult Rows"]
    DW --> RPT["SQL Server [rpt]<br/>Parity & Concentration Procs"]
    DW --> DUCK["DuckDB Parity Mirror<br/>Portable Cloud/Docker DB"]
    DW --> ML["Leak-Free ML Pipeline<br/>StratifiedGroupKFold + Calibration"]
    RPT --> RDL["Power BI & RDL 2016<br/>Paginated Reports"]
    DW --> API["FastAPI REST API<br/>(SQL Server + DuckDB Parity)"]
    ML --> API
    API --> UI["React 19 + TypeScript UI<br/>Swiss Sports Intelligence"]
```

---

## Key Verified Findings

### Task 1: Physical Separation Across Sports (`N >= 30`, 1996–2016)
Ranked by **Composite Anthropometric Separation Index (CASI)** combining 5-fold athlete-grouped CV ROC-AUC and peak Cliff's $|\delta|$ on `dw.vw_AthleteSportProfileDeduplicated` (`76,514` deduplicated profiles):

| Tier | Sport | Medallists ($N$) | Mean CASI | Within-Sport CV AUC | Key Morphological Driver |
|---|---|---:|---:|---:|---|
| **High** | **Rhythmic Gymnastics** | 123 | `0.420` | `0.721` | Height $+4.0\text{ cm}$ ($\delta = +0.386$, FDR $q < 0.001$) |
| **High** | **Alpine Skiing** | 109 | `0.417` | `0.719` | Weight $+5.0\text{ kg}$ (M), Age $+2.0\text{–}3.0\text{ yr}$ ($\delta \approx 0.37$) |
| **High** | **Luge** | 48 | `0.409` | `0.691` | Age $+4.5\text{ yr}$ ($\delta = +0.450$, FDR $q < 0.001$) |
| **Low** | **Baseball** | 276 | `0.011` | `0.436` | Median $\Delta = 0.0$ across Age, Height, Weight |
| **Low** | **Judo** | 335 | `0.033` | `0.501` | Weight classes neutralize sport-wide size differentials |
| **Low** | **Weightlifting** | 255 | `0.045` | `0.504` | Weight classes equalize mass across podium tiers |

### ML Benchmark & Calibration (5-Fold `StratifiedGroupKFold` + 2014–2016 Holdout)
All transformers (`AnthropometricFeatureBuilder`: sport×sex z-scores, Mahalanobis distance to medallist centroid, Ponderal Index) fit strictly inside training folds with **0% Athlete-ID overlap**:

| Model Family | 5-Fold Group-CV ROC-AUC | 2014–2016 Holdout ROC-AUC | Holdout Brier Score | Holdout ECE |
|---|---:|---:|---:|---:|
| LogisticRegression | `0.6741` | `0.6620` | `0.1339` | `0.0092` |
| RandomForest | `0.6637` | `0.6550` | `0.1341` | `0.0067` |
| **HistGradientBoosting (Sigmoid Cal.)** | **`0.6814`** | **`0.6690`** | **`0.1330`** | **`0.0062`** |
| LightGBM | `0.6713` | `0.6662` | `0.1333` | `0.0084` |

### Task 2: Gender Parity, Concentration (HHI) & Podium Openness
- **Gender Parity:** Summer women's entry share climbed monotonically from **36.34%** (1996) to **45.46%** (2016; **+9.12 pp**, Kendall $\tau = 1.000$, $p = 0.0028$); Winter rose from **38.39%** (1998) to **41.36%** (2014).
- **Medal Concentration:** Applying team-event deduplication (`14,420` raw rows $\to$ `6,830` NOC medals), Summer HHI stayed flat (`442.9 -> 417.6`, $p = 0.77$), whereas **Winter Gold HHI dropped significantly** (`995.8 -> 758.1`, $p = 0.036$) as Gold-medalling NOCs expanded from `15` to `21` ($p = 0.014$).
- **Openness Metric (`NOC Medal Conversion Rate`):** Defined as `DistinctMedallingNOCs / DistinctParticipatingNOCs * 100` (`40.1% -> 41.5%` in Summer; `29.6% -> 30.2%` in Winter).

---

## Interactive Analytics Console

| Executive NOC Brief | Task 1 What-If Profile Explorer & ML Lab |
|---|---|
| ![Executive Brief](reports/charts/ui_overview.png) | ![Profile Explorer](reports/charts/ui_benchmark.png) |
| **Task 2 Gender Parity & Drill-Through** | **Task 2 Medal Concentration & Openness** |
| ![Gender Parity](reports/charts/ui_parity.png) | ![Medal Concentration](reports/charts/ui_concentration.png) |

---

## Quickstart

### 1. Local Full-Stack Setup (SQL Server LocalDB + FastAPI + React)
```powershell
# 1. Python 3.13 environment via uv
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"

# 2. Download Figshare dataset (athlete_events.csv + noc_regions.csv)
.venv\Scripts\python.exe scripts\download_data.py

# 3. Build PodiumPathwayDB on SQL Server LocalDB & create backup
powershell -ExecutionPolicy Bypass -File scripts\build_database.ps1

# 4. Build portable DuckDB mirror & verify 100% SQL Server parity
.venv\Scripts\python.exe scripts\build_duckdb_mirror.py

# 5. Train & calibrate ML pipeline + inferential statistics
.venv\Scripts\python.exe -m ml.train

# 6. Run backend API & frontend UI
.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
# In a second terminal:
cd frontend; npm install; npm run dev
```

### 2. One-Command Containerized Boot (Docker Compose)
```bash
docker compose up --build
# Open http://localhost:8080 (API docs at http://localhost:8000/docs)
```

### 3. Generate Verified PDFs & Submission Archive
```powershell
.venv\Scripts\python.exe scripts\generate_reports.py
powershell -ExecutionPolicy Bypass -File scripts\package_submission.ps1
```

---

## REST API Reference (`/api/v1`)

| Method & Path | Purpose |
|---|---|
| `GET /api/v1/health` | Active engine (`sqlserver` / `duckdb`), row counts, scope, provenance |
| `GET /api/v1/filters` | Cascading `Season -> Games -> Sport` options |
| `GET /api/v1/benchmarks/summary` | `PERCENTILE_CONT` medallist vs non-medallist quantiles |
| `POST /api/v1/benchmarks/evaluate` | Executes `usp_ProfileBenchmark` + KDE curves + ML scoring + attributions |
| `GET /api/v1/benchmarks/separation` | Ranked sport CASI, Cliff's $\delta$, BH-FDR $q$-values, Top 3 High/Low |
| `GET /api/v1/ml/model-card` | Cross-model CV/Holdout metrics, 10-bin calibration curve, importance |
| `GET /api/v1/parity/statement` | `rpt.usp_ParityStatement` + `LAG()` deltas + trend stats |
| `GET /api/v1/parity/drillthrough` | `rpt.usp_ParityEventDrillthrough` event breakdown |
| `GET /api/v1/concentration/audit` | `rpt.usp_MedalConcentration` HHI, Top-5 share, openness, Top NOCs |
| `GET /api/v1/quality/audit` | `dq.DataQualityAudit`, column profiles, sport×decade missingness |

---

## Ethics, Privacy & Provenance
- **Dataset Provenance:** Randi Griffin (2018), *Olympic history: longitudinal data scraped from www.sports-reference.com*, Figshare DOI [`10.6084/m9.figshare.6121274.v1`](https://doi.org/10.6084/m9.figshare.6121274.v1). Third-party historical data may contain missing biometrics and transcription gaps.
- **Privacy by Design:** Athlete `Name` is quarantined in staging and excluded from `dw.DimAthlete`, analytical views, API payloads, ML features, and reports.
- **Non-Exclusion Mandate:** Physical-profile benchmarks and ML relative-likelihood indices are descriptive references only and **must never** be used to exclude athletes from selection or funding.
