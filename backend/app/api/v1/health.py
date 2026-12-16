"""Health and cascading filter endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.app.core.config import settings
from backend.app.domain.constants import DATASET_PROVENANCE_NOTE, ETHICAL_NON_EXCLUSION_NOTICE
from backend.app.domain.schemas import FilterOptionsResponse, GamesOption, HealthResponse
from backend.app.repositories.base import AnalyticsRepository
from backend.app.repositories.factory import get_repository
from ml.inference import load_metrics_report

router = APIRouter(tags=["System & Filters"])
RepoDep = Annotated[AnalyticsRepository, Depends(get_repository)]


@router.get("/health", response_model=HealthResponse)
def health_check(repo: RepoDep) -> HealthResponse:
    counts = repo.get_warehouse_counts()
    metrics = load_metrics_report()
    return HealthResponse(
        status="ok",
        app_version=settings.app_version,
        active_backend=repo.backend_name,  # type: ignore[arg-type]
        model_version=str(metrics["model_version"]),
        dataset_scope="Atlanta 1996 – Rio 2016 (6 Summer, 5 Winter Games)",
        staged_rows=counts["staged_rows"],
        fact_result_rows=counts["fact_result_rows"],
        deduplicated_profiles=counts["deduplicated_profiles"],
        deduplicated_noc_medals=counts["deduplicated_noc_medals"],
        provenance_note=DATASET_PROVENANCE_NOTE,
        ethical_notice=ETHICAL_NON_EXCLUSION_NOTICE,
    )


@router.get("/filters", response_model=FilterOptionsResponse)
def get_filter_options(
    repo: RepoDep,
    season: str | None = Query(default=None, pattern="^(Summer|Winter|All)$"),
    from_year: int | None = Query(default=None, ge=1996, le=2016),
    to_year: int | None = Query(default=None, ge=1996, le=2016),
) -> FilterOptionsResponse:
    raw = repo.get_filter_options(season=season, from_year=from_year, to_year=to_year)
    games = [
        GamesOption(
            games_key=int(g["GamesKey"]),
            games_name=str(g["GamesName"]),
            games_year=int(g["GamesYear"]),
            season=g["Season"],
            host_city=str(g["HostCity"]),
        )
        for g in raw["games"]
    ]
    return FilterOptionsResponse(
        seasons=["Summer", "Winter"],
        games=games,
        sports=raw["sports"],
        sexes=["F", "M"],
    )
