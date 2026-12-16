"""Task 1 Benchmarking & Physical Separation API endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from backend.app.domain.schemas import (
    BenchmarkSummaryResponse,
    ProfileEvaluateRequest,
    ProfileEvaluateResponse,
)
from backend.app.repositories.base import AnalyticsRepository
from backend.app.repositories.factory import get_repository
from backend.app.services.benchmark_service import BenchmarkService

router = APIRouter(prefix="/benchmarks", tags=["Task 1: Profile Benchmarks"])
RepoDep = Annotated[AnalyticsRepository, Depends(get_repository)]


@router.get("/summary", response_model=BenchmarkSummaryResponse)
def get_benchmark_summary(
    repo: RepoDep,
    sport: str = Query(min_length=2, max_length=100),
    sex: str = Query(pattern="^(F|M)$"),
) -> BenchmarkSummaryResponse:
    return BenchmarkService(repo).get_summary(sport=sport, sex=sex)


@router.post("/evaluate", response_model=ProfileEvaluateResponse)
def evaluate_profile(
    payload: ProfileEvaluateRequest,
    repo: RepoDep,
) -> ProfileEvaluateResponse:
    return BenchmarkService(repo).evaluate(payload)


@router.get("/separation")
def get_physical_separation(repo: RepoDep) -> dict[str, Any]:
    return BenchmarkService(repo).get_separation_report()
