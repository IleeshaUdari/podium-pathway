"""FastAPI application entry point for Podium Pathway."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.router import api_router
from backend.app.core.config import settings
from backend.app.core.exceptions import DomainError
from backend.app.core.logging import configure_logging
from backend.app.repositories.factory import get_repository
from ml.inference import load_bundle, load_metrics_report, load_separation_stats

logger = configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    repo = get_repository()
    load_bundle()
    load_metrics_report()
    load_separation_stats()
    logger.info("Startup complete using repository backend=%s", repo.backend_name)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Podium Pathway: Athlete Profile Benchmarking, ML Performance Intelligence, "
            "and Olympic Parity Audit API (Atlanta 1996 – Rio 2016)."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_timing_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        return response

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    app.include_router(api_router)
    return app


app = create_app()
