"""API v1 router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1 import benchmarks, concentration, health, ml, parity, quality

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(benchmarks.router)
api_router.include_router(ml.router)
api_router.include_router(parity.router)
api_router.include_router(concentration.router)
api_router.include_router(quality.router)
