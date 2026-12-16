"""Task 2 Medal Concentration & Openness API endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.app.domain.schemas import ConcentrationAuditResponse
from backend.app.repositories.base import AnalyticsRepository
from backend.app.repositories.factory import get_repository
from backend.app.services.concentration_service import ConcentrationService

router = APIRouter(prefix="/concentration", tags=["Task 2: Medal Concentration"])
RepoDep = Annotated[AnalyticsRepository, Depends(get_repository)]


@router.get("/audit", response_model=ConcentrationAuditResponse)
def get_concentration_audit(
    repo: RepoDep,
    season: str = Query(default="Summer", pattern="^(Summer|Winter)$"),
    medal_scope: str = Query(default="ALL", pattern="^(ALL|GOLD)$"),
    games_year: int | None = Query(default=None, ge=1996, le=2016),
) -> ConcentrationAuditResponse:
    return ConcentrationService(repo).get_audit(
        season=season, medal_scope=medal_scope, selected_games_year=games_year
    )
