"""Task 2 Gender Parity Statement & Drill-Through API endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.app.core.exceptions import ValidationDomainError
from backend.app.domain.schemas import ParityDrillthroughResponse, ParityStatementResponse
from backend.app.repositories.base import AnalyticsRepository
from backend.app.repositories.factory import get_repository
from backend.app.services.parity_service import ParityService

router = APIRouter(prefix="/parity", tags=["Task 2: Gender Parity"])
RepoDep = Annotated[AnalyticsRepository, Depends(get_repository)]


@router.get("/statement", response_model=ParityStatementResponse)
def get_parity_statement(
    repo: RepoDep,
    season: str = Query(default="Summer", pattern="^(Summer|Winter)$"),
    from_year: int = Query(default=1996, ge=1996, le=2016),
    to_year: int = Query(default=2016, ge=1996, le=2016),
    sport: str | None = Query(default=None, max_length=100),
) -> ParityStatementResponse:
    if from_year > to_year:
        raise ValidationDomainError("from_year cannot exceed to_year.")
    return ParityService(repo).get_statement(
        season=season, from_year=from_year, to_year=to_year, sport=sport
    )


@router.get("/drillthrough", response_model=ParityDrillthroughResponse)
def get_parity_drillthrough(
    repo: RepoDep,
    season: str = Query(pattern="^(Summer|Winter)$"),
    games_year: int = Query(ge=1996, le=2016),
    sport: str = Query(min_length=2, max_length=100),
) -> ParityDrillthroughResponse:
    return ParityService(repo).get_drillthrough(
        season=season, games_year=games_year, sport=sport
    )
