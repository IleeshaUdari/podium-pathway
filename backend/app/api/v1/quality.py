"""Data Quality Audit & Star Schema Lineage API endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.app.domain.schemas import QualityAuditResponse
from backend.app.repositories.base import AnalyticsRepository
from backend.app.repositories.factory import get_repository
from backend.app.services.quality_service import QualityService

router = APIRouter(prefix="/quality", tags=["Data Quality & Governance"])
RepoDep = Annotated[AnalyticsRepository, Depends(get_repository)]


@router.get("/audit", response_model=QualityAuditResponse)
def get_quality_audit(repo: RepoDep) -> QualityAuditResponse:
    return QualityService(repo).get_audit()
