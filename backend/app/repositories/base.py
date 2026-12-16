"""Abstract repository protocol shared by SQL Server and DuckDB adapters."""

from __future__ import annotations

from typing import Any, Protocol


class AnalyticsRepository(Protocol):
    backend_name: str

    def get_warehouse_counts(self) -> dict[str, int]: ...

    def get_filter_options(
        self,
        season: str | None = None,
        from_year: int | None = None,
        to_year: int | None = None,
    ) -> dict[str, Any]: ...

    def get_sport_season(self, sport: str) -> str: ...

    def get_benchmark_summary(self, sport: str, sex: str) -> list[dict[str, Any]]: ...

    def evaluate_profile_benchmark(
        self,
        sport: str,
        sex: str,
        from_year: int,
        to_year: int,
        age: float,
        height_cm: float,
        weight_kg: float,
    ) -> dict[str, Any] | None: ...

    def get_cohort_biometrics(
        self,
        sport: str,
        sex: str,
        from_year: int,
        to_year: int,
    ) -> list[dict[str, Any]]: ...

    def get_parity_statement(
        self,
        season: str,
        from_year: int,
        to_year: int,
        sport: str | None = None,
    ) -> list[dict[str, Any]]: ...

    def get_parity_drillthrough(
        self,
        season: str,
        games_year: int,
        sport: str,
    ) -> list[dict[str, Any]]: ...

    def get_medal_concentration(
        self,
        season: str,
        medal_scope: str,
    ) -> list[dict[str, Any]]: ...

    def get_top_noc_hierarchy(
        self,
        season: str,
        games_year: int,
        medal_scope: str,
        top_n: int = 10,
    ) -> list[dict[str, Any]]: ...

    def get_quality_audit(self) -> dict[str, Any]: ...
