"""Core configuration and runtime utilities."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PODIUM_", extra="ignore")

    app_name: str = "Podium Pathway Analytics API"
    app_version: str = "1.0.0"
    db_backend: Literal["auto", "sqlserver", "duckdb"] = "auto"
    sqlserver_conn_str: str = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=(localdb)\\MSSQLLocalDB;"
        "DATABASE=PodiumPathwayDB;"
        "Trusted_Connection=yes;"
    )
    duckdb_path: Path = ROOT_DIR / "data" / "processed" / "podium_pathway.duckdb"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://localhost:8080",
    ]


settings = Settings()
