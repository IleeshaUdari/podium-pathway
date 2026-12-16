"""Microsoft SQL Server repository adapter for PodiumPathwayDB."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pyodbc


def _clean_val(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    return v


def _rows_to_dicts(cursor: pyodbc.Cursor) -> list[dict[str, Any]]:
    cols = [col[0] for col in cursor.description]
    return [
        {col: _clean_val(val) for col, val in zip(cols, row, strict=True)}
        for row in cursor.fetchall()
    ]


class SqlServerRepository:
    backend_name = "sqlserver"

    def __init__(self, conn_str: str) -> None:
        self._conn_str = conn_str

    def _connect(self) -> pyodbc.Connection:
        return pyodbc.connect(self._conn_str, timeout=10)

    def ping(self) -> bool:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM dw.FactResult WHERE 1 = 0")
            return True

    def get_warehouse_counts(self) -> dict[str, int]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT
                    (SELECT COUNT(*) FROM stg.RawAthleteEvents) AS staged_rows,
                    (SELECT COUNT(*) FROM dw.FactResult) AS fact_result_rows,
                    (SELECT COUNT(*) FROM dw.vw_AthleteSportProfileDeduplicated) AS deduplicated_profiles,
                    (SELECT COUNT(*) FROM dw.vw_TeamDeduplicatedMedals) AS deduplicated_noc_medals,
                    (SELECT COUNT(*) FROM dw.DimAthlete) AS dim_athletes,
                    (SELECT COUNT(*) FROM dw.DimEvent) AS dim_events,
                    (SELECT COUNT(*) FROM dw.DimGames) AS dim_games,
                    (SELECT COUNT(*) FROM dw.DimNOC) AS dim_nocs,
                    (SELECT COUNT(*) FROM dw.FactResult WHERE IsMedallist = 1) AS raw_medallist_rows
            """)
            row = cur.fetchone()
            cols = [c[0] for c in cur.description]
            return {c: int(v) for c, v in zip(cols, row, strict=True)}

    def get_filter_options(
        self,
        season: str | None = None,
        from_year: int | None = None,
        to_year: int | None = None,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "EXEC rpt.usp_CascadingFilterOptions @Season = ?, @FromYear = ?, @ToYear = ?",
                (season, from_year, to_year),
            )
            games = _rows_to_dicts(cur)
            sports: list[str] = []
            if cur.nextset():
                sports = [str(r[0]) for r in cur.fetchall()]
            return {"games": games, "sports": sports}

    def get_sport_season(self, sport: str) -> str:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT TOP 1 g.Season
                FROM dw.FactResult f
                INNER JOIN dw.DimEvent e ON f.EventKey = e.EventKey
                INNER JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
                WHERE e.Sport = ?
                GROUP BY g.Season
                ORDER BY COUNT(*) DESC
                """,
                (sport,),
            )
            row = cur.fetchone()
            return str(row[0]) if row else "Summer"

    def get_benchmark_summary(self, sport: str, sex: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT *
                FROM dw.vw_BenchmarkMedallistVsNonMedallist
                WHERE Sport = ? AND Sex = ?
                ORDER BY CohortGroup
                """,
                (sport, sex),
            )
            return _rows_to_dicts(cur)

    def evaluate_profile_benchmark(
        self,
        sport: str,
        sex: str,
        from_year: int,
        to_year: int,
        age: float,
        height_cm: float,
        weight_kg: float,
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                EXEC dbo.usp_ProfileBenchmark
                    @Sport = ?, @Sex = ?, @FromYear = ?, @ToYear = ?,
                    @Age = ?, @HeightCm = ?, @WeightKg = ?
                """,
                (sport, sex, from_year, to_year, age, height_cm, weight_kg),
            )
            rows = _rows_to_dicts(cur)
            return rows[0] if rows else None

    def get_cohort_biometrics(
        self,
        sport: str,
        sex: str,
        from_year: int,
        to_year: int,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT Age, HeightCm, WeightKg, CohortGroup
                FROM dw.vw_AthleteSportProfileDeduplicated
                WHERE Sport = ? AND Sex = ? AND GamesYear BETWEEN ? AND ?
                """,
                (sport, sex, from_year, to_year),
            )
            return _rows_to_dicts(cur)

    def get_parity_statement(
        self,
        season: str,
        from_year: int,
        to_year: int,
        sport: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "EXEC rpt.usp_ParityStatement @Season = ?, @FromYear = ?, @ToYear = ?, @Sport = ?",
                (season, from_year, to_year, sport),
            )
            return _rows_to_dicts(cur)

    def get_parity_drillthrough(
        self,
        season: str,
        games_year: int,
        sport: str,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "EXEC rpt.usp_ParityEventDrillthrough @Season = ?, @GamesYear = ?, @Sport = ?",
                (season, games_year, sport),
            )
            return _rows_to_dicts(cur)

    def get_medal_concentration(
        self,
        season: str,
        medal_scope: str,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "EXEC rpt.usp_MedalConcentration @Season = ?, @MedalScope = ?",
                (season, medal_scope),
            )
            return _rows_to_dicts(cur)

    def get_top_noc_hierarchy(
        self,
        season: str,
        games_year: int,
        medal_scope: str,
        top_n: int = 10,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "EXEC rpt.usp_TopNOCHierarchy @Season = ?, @GamesYear = ?, @MedalScope = ?, @TopN = ?",
                (season, games_year, medal_scope, top_n),
            )
            return _rows_to_dicts(cur)

    def get_quality_audit(self) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM dq.DataQualityAudit ORDER BY RuleCode")
            rules = _rows_to_dicts(cur)

            cur.execute(
                "SELECT * FROM dq.ColumnProfileSummary ORDER BY ScopeLabel, ProfileID"
            )
            profiles = _rows_to_dicts(cur)

            cur.execute("""
                SELECT Sport, DecadeLabel, DecadeStartYear, InAnalysisScope, TotalRows,
                       MissingAgePct, MissingHeightPct, MissingWeightPct
                FROM dq.MissingnessBySportDecade
                WHERE TotalRows >= 50
                ORDER BY Sport, DecadeStartYear
            """)
            missingness = _rows_to_dicts(cur)
            return {
                "rules": rules,
                "column_profiles": profiles,
                "missingness": missingness,
            }
