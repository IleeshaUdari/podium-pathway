"""Repository dependency factory supporting SQL Server LocalDB and DuckDB."""

from __future__ import annotations

import logging
from functools import lru_cache

from backend.app.core.config import settings
from backend.app.core.exceptions import RepositoryUnavailableError
from backend.app.repositories.base import AnalyticsRepository
from backend.app.repositories.duckdb_repo import DuckDbRepository
from backend.app.repositories.sqlserver import SqlServerRepository

logger = logging.getLogger("podium_pathway.repo")


@lru_cache(maxsize=1)
def get_repository() -> AnalyticsRepository:
    mode = settings.db_backend
    if mode in ("auto", "sqlserver"):
        try:
            sql_repo = SqlServerRepository(settings.sqlserver_conn_str)
            sql_repo.ping()
            logger.info("Connected to primary Microsoft SQL Server warehouse (PodiumPathwayDB).")
            return sql_repo
        except Exception as exc:
            if mode == "sqlserver":
                raise RepositoryUnavailableError(f"SQL Server unavailable: {exc}") from exc
            logger.warning("SQL Server LocalDB unreachable (%s); falling back to DuckDB mirror.", exc)

    if settings.duckdb_path.exists():
        logger.info("Connected to portable DuckDB mirror (%s).", settings.duckdb_path)
        return DuckDbRepository(settings.duckdb_path)

    raise RepositoryUnavailableError("Neither SQL Server PodiumPathwayDB nor DuckDB mirror is available.")
