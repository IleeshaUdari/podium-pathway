"""Integration and parity tests for the Podium Pathway FastAPI backend."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.main import create_app
from backend.app.repositories.duckdb_repo import DuckDbRepository
from backend.app.repositories.sqlserver import SqlServerRepository


def test_api_endpoints_happy_paths_and_privacy() -> None:
    app = create_app()
    with TestClient(app) as client:
        # 1. Health
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        hj = h.json()
        assert hj["staged_rows"] == 271116
        assert hj["fact_result_rows"] == 102643
        assert hj["deduplicated_noc_medals"] == 6830

        # 2. Filters
        f = client.get("/api/v1/filters", params={"season": "Summer"})
        assert f.status_code == 200
        assert len(f.json()["games"]) == 6
        assert "Rowing" in f.json()["sports"]

        # 3. Benchmark summary & evaluation (Rowing F)
        s = client.get("/api/v1/benchmarks/summary", params={"sport": "Rowing", "sex": "F"})
        assert s.status_code == 200
        assert s.json()["is_low_sample_size"] is False

        ev = client.post(
            "/api/v1/benchmarks/evaluate",
            json={
                "sport": "Rowing",
                "sex": "F",
                "from_year": 1996,
                "to_year": 2016,
                "age": 26.0,
                "height_cm": 182.0,
                "weight_kg": 76.0,
            },
        )
        assert ev.status_code == 200
        ev_json = ev.json()
        assert ev_json["medallist_n"] == 349
        assert ev_json["is_low_sample_size"] is False
        assert ev_json["ml_assessment"] is not None
        assert len(ev_json["height_distribution"]) > 10
        assert len(ev_json["scatter_sample"]) > 50

        # Privacy assertion: zero athlete PII names in payloads
        raw_text = json.dumps(ev_json)
        assert "Michael Fred Phelps" not in raw_text
        assert "athlete_name" not in raw_text.lower()

        # 4. Empty result handling (Summer sport in Winter-only year 2014)
        empty_ev = client.post(
            "/api/v1/benchmarks/evaluate",
            json={
                "sport": "Rowing",
                "sex": "F",
                "from_year": 2014,
                "to_year": 2014,
                "age": 26.0,
                "height_cm": 182.0,
                "weight_kg": 76.0,
            },
        )
        assert empty_ev.status_code == 200
        assert empty_ev.json()["empty_result"] is True
        assert empty_ev.json()["empty_message"]

        # 5. Low sample-size warning trigger (1-year window or smaller cohort)
        small_ev = client.post(
            "/api/v1/benchmarks/evaluate",
            json={
                "sport": "Golf",
                "sex": "F",
                "from_year": 2016,
                "to_year": 2016,
                "age": 25.0,
                "height_cm": 170.0,
                "weight_kg": 62.0,
            },
        )
        assert small_ev.status_code == 200
        assert small_ev.json()["is_low_sample_size"] is True

        # 6. Separation & ML Model Card
        sep = client.get("/api/v1/benchmarks/separation")
        assert sep.status_code == 200
        assert len(sep.json()["top3_high_separation_sports"]) == 3

        mc = client.get("/api/v1/ml/model-card")
        assert mc.status_code == 200
        assert mc.json()["metrics"]["winning_model"] == "HistGradientBoosting"

        # 7. Parity statement + empty parameter combo + drill-through
        par = client.get(
            "/api/v1/parity/statement",
            params={"season": "Summer", "from_year": 1996, "to_year": 2016, "sport": "Rowing"},
        )
        assert par.status_code == 200
        assert par.json()["row_count"] == 6

        par_empty = client.get(
            "/api/v1/parity/statement",
            params={"season": "Winter", "from_year": 1996, "to_year": 2016, "sport": "Rowing"},
        )
        assert par_empty.status_code == 200
        assert par_empty.json()["row_count"] == 0
        assert par_empty.json()["empty_message"] is not None

        drill = client.get(
            "/api/v1/parity/drillthrough",
            params={"season": "Summer", "games_year": 2016, "sport": "Rowing"},
        )
        assert drill.status_code == 200
        assert drill.json()["row_count"] == 14

        # 8. Concentration + Quality
        conc = client.get("/api/v1/concentration/audit", params={"season": "Summer", "medal_scope": "ALL"})
        assert conc.status_code == 200
        assert len(conc.json()["rows"]) == 6
        assert len(conc.json()["top_nocs"]) >= 10

        qual = client.get("/api/v1/quality/audit")
        assert qual.status_code == 200
        assert len(qual.json()["rules"]) == 10


def test_validation_rejects_inverted_year_range() -> None:
    app = create_app()
    with TestClient(app) as client:
        res = client.get("/api/v1/parity/statement", params={"season": "Summer", "from_year": 2016, "to_year": 2000})
        assert res.status_code == 422


def test_sqlserver_duckdb_parity_when_localdb_running() -> None:
    duck = DuckDbRepository(settings.duckdb_path)
    try:
        sql = SqlServerRepository(settings.sqlserver_conn_str)
        sql.ping()
    except Exception:
        return  # Skip gracefully in headless Linux CI where LocalDB is absent

    assert sql.get_warehouse_counts() == duck.get_warehouse_counts()

    sql_bench = sql.evaluate_profile_benchmark("Rowing", "F", 1996, 2016, 26.0, 182.0, 76.0)
    duck_bench = duck.evaluate_profile_benchmark("Rowing", "F", 1996, 2016, 26.0, 182.0, 76.0)
    assert sql_bench is not None and duck_bench is not None
    for k in ("AllParticipantN", "MedallistN", "HeightPctMedallist", "MedHeightMedian", "WeightPctAll"):
        assert float(sql_bench[k]) == float(duck_bench[k]), f"Mismatch on {k}"

    sql_conc = sql.get_medal_concentration("Summer", "ALL")
    duck_conc = duck.get_medal_concentration("Summer", "ALL")
    assert len(sql_conc) == len(duck_conc)
    for r1, r2 in zip(sql_conc, duck_conc, strict=True):
        assert float(r1["HHI_10000"]) == float(r2["HHI_10000"])
        assert float(r1["Top5SharePct"]) == float(r2["Top5SharePct"])
        assert int(r1["DistinctMedallingNOCs"]) == int(r2["DistinctMedallingNOCs"])
