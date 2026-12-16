"""Portable DuckDB repository adapter matching PodiumPathwayDB contracts 1:1."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import duckdb


def _norm(v: Any) -> Any:
    if hasattr(v, "item"):
        return v.item()
    return v


class DuckDbRepository:
    backend_name = "duckdb"

    def __init__(self, db_path: Path) -> None:
        if not db_path.exists():
            raise FileNotFoundError(
                f"DuckDB mirror not found at {db_path}. Run scripts/build_duckdb_mirror.py."
            )
        self._db_path = db_path
        self._lock = threading.Lock()

    def _query_dicts(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            con = duckdb.connect(str(self._db_path), read_only=True)
            try:
                rel = con.execute(sql, list(params))
                cols = [d[0] for d in rel.description]
                rows = rel.fetchall()
                return [
                    {col: _norm(val) for col, val in zip(cols, row, strict=True)}
                    for row in rows
                ]
            finally:
                con.close()

    def get_warehouse_counts(self) -> dict[str, int]:
        rows = self._query_dicts("""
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
        return {k: int(v) for k, v in rows[0].items()}

    def get_filter_options(
        self,
        season: str | None = None,
        from_year: int | None = None,
        to_year: int | None = None,
    ) -> dict[str, Any]:
        season_filter = None if season in (None, "", "All") else season
        games = self._query_dicts(
            """
            SELECT DISTINCT GamesKey, GamesName, GamesYear, Season, HostCity
            FROM dw.DimGames
            WHERE (? IS NULL OR Season = ?)
            ORDER BY GamesYear, Season
            """,
            [season_filter, season_filter],
        )
        sports_rows = self._query_dicts(
            """
            SELECT DISTINCT e.Sport
            FROM dw.FactResult f
            JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
            JOIN dw.DimEvent e ON f.EventKey = e.EventKey
            WHERE (? IS NULL OR g.Season = ?)
              AND (? IS NULL OR g.GamesYear >= ?)
              AND (? IS NULL OR g.GamesYear <= ?)
            ORDER BY e.Sport
            """,
            [season_filter, season_filter, from_year, from_year, to_year, to_year],
        )
        return {"games": games, "sports": [str(r["Sport"]) for r in sports_rows]}

    def get_sport_season(self, sport: str) -> str:
        rows = self._query_dicts(
            """
            SELECT g.Season
            FROM dw.FactResult f
            JOIN dw.DimEvent e ON f.EventKey = e.EventKey
            JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
            WHERE e.Sport = ?
            GROUP BY g.Season
            ORDER BY COUNT(*) DESC
            LIMIT 1
            """,
            [sport],
        )
        return str(rows[0]["Season"]) if rows else "Summer"

    def get_benchmark_summary(self, sport: str, sex: str) -> list[dict[str, Any]]:
        return self._query_dicts(
            """
            SELECT *
            FROM dw.vw_BenchmarkMedallistVsNonMedallist
            WHERE Sport = ? AND Sex = ?
            ORDER BY CohortGroup
            """,
            [sport, sex],
        )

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
        rows = self._query_dicts(
            """
            WITH Windowed AS (
                SELECT Age, HeightCm, WeightKg, IsMedallist
                FROM dw.vw_AthleteSportProfileDeduplicated
                WHERE Sport = ? AND Sex = ? AND GamesYear BETWEEN ? AND ?
            ),
            Agg AS (
                SELECT
                    COUNT(*) AS AllParticipantN,
                    SUM(CASE WHEN IsMedallist = 1 THEN 1 ELSE 0 END) AS MedallistN,
                    COUNT(Age) AS AllAgeN,
                    COUNT(HeightCm) AS AllHeightN,
                    COUNT(WeightKg) AS AllWeightN,
                    SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL THEN 1 ELSE 0 END) AS MedAgeN,
                    SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL THEN 1 ELSE 0 END) AS MedHeightN,
                    SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL THEN 1 ELSE 0 END) AS MedWeightN,
                    ROUND(100.0 * (SUM(CASE WHEN Age IS NOT NULL AND Age < ? THEN 1.0 ELSE 0.0 END) + 0.5 * SUM(CASE WHEN Age IS NOT NULL AND Age = ? THEN 1.0 ELSE 0.0 END)) / NULLIF(COUNT(Age), 0), 2) AS AgePctAll,
                    ROUND(100.0 * (SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL AND Age < ? THEN 1.0 ELSE 0.0 END) + 0.5 * SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL AND Age = ? THEN 1.0 ELSE 0.0 END)) / NULLIF(SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL THEN 1.0 ELSE 0.0 END), 0), 2) AS AgePctMedallist,
                    ROUND(100.0 * (SUM(CASE WHEN HeightCm IS NOT NULL AND HeightCm < ? THEN 1.0 ELSE 0.0 END) + 0.5 * SUM(CASE WHEN HeightCm IS NOT NULL AND HeightCm = ? THEN 1.0 ELSE 0.0 END)) / NULLIF(COUNT(HeightCm), 0), 2) AS HeightPctAll,
                    ROUND(100.0 * (SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL AND HeightCm < ? THEN 1.0 ELSE 0.0 END) + 0.5 * SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL AND HeightCm = ? THEN 1.0 ELSE 0.0 END)) / NULLIF(SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL THEN 1.0 ELSE 0.0 END), 0), 2) AS HeightPctMedallist,
                    ROUND(100.0 * (SUM(CASE WHEN WeightKg IS NOT NULL AND WeightKg < ? THEN 1.0 ELSE 0.0 END) + 0.5 * SUM(CASE WHEN WeightKg IS NOT NULL AND WeightKg = ? THEN 1.0 ELSE 0.0 END)) / NULLIF(COUNT(WeightKg), 0), 2) AS WeightPctAll,
                    ROUND(100.0 * (SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL AND WeightKg < ? THEN 1.0 ELSE 0.0 END) + 0.5 * SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL AND WeightKg = ? THEN 1.0 ELSE 0.0 END)) / NULLIF(SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL THEN 1.0 ELSE 0.0 END), 0), 2) AS WeightPctMedallist
                FROM Windowed
            ),
            MedQ AS (
                SELECT
                    ROUND(QUANTILE_CONT(Age, 0.25), 2) AS MedAgeP25,
                    ROUND(QUANTILE_CONT(Age, 0.50), 2) AS MedAgeMedian,
                    ROUND(QUANTILE_CONT(Age, 0.75), 2) AS MedAgeP75,
                    ROUND(QUANTILE_CONT(HeightCm, 0.25), 2) AS MedHeightP25,
                    ROUND(QUANTILE_CONT(HeightCm, 0.50), 2) AS MedHeightMedian,
                    ROUND(QUANTILE_CONT(HeightCm, 0.75), 2) AS MedHeightP75,
                    ROUND(QUANTILE_CONT(WeightKg, 0.25), 2) AS MedWeightP25,
                    ROUND(QUANTILE_CONT(WeightKg, 0.50), 2) AS MedWeightMedian,
                    ROUND(QUANTILE_CONT(WeightKg, 0.75), 2) AS MedWeightP75
                FROM Windowed WHERE IsMedallist = 1
            ),
            AllQ AS (
                SELECT
                    ROUND(QUANTILE_CONT(Age, 0.25), 2) AS AllAgeP25,
                    ROUND(QUANTILE_CONT(Age, 0.50), 2) AS AllAgeMedian,
                    ROUND(QUANTILE_CONT(Age, 0.75), 2) AS AllAgeP75,
                    ROUND(QUANTILE_CONT(HeightCm, 0.25), 2) AS AllHeightP25,
                    ROUND(QUANTILE_CONT(HeightCm, 0.50), 2) AS AllHeightMedian,
                    ROUND(QUANTILE_CONT(HeightCm, 0.75), 2) AS AllHeightP75,
                    ROUND(QUANTILE_CONT(WeightKg, 0.25), 2) AS AllWeightP25,
                    ROUND(QUANTILE_CONT(WeightKg, 0.50), 2) AS AllWeightMedian,
                    ROUND(QUANTILE_CONT(WeightKg, 0.75), 2) AS AllWeightP75
                FROM Windowed
            )
            SELECT
                ? AS Sport, ? AS Sex, ? AS FromYear, ? AS ToYear,
                ? AS InputAge, ? AS InputHeightCm, ? AS InputWeightKg,
                a.AllParticipantN, a.MedallistN,
                a.AllAgeN, a.AllHeightN, a.AllWeightN,
                a.MedAgeN, a.MedHeightN, a.MedWeightN,
                ROUND(100.0 * a.AllHeightN / NULLIF(a.AllParticipantN, 0), 2) AS AllHeightCompletenessPct,
                ROUND(100.0 * a.AllWeightN / NULLIF(a.AllParticipantN, 0), 2) AS AllWeightCompletenessPct,
                ROUND(100.0 * a.MedHeightN / NULLIF(a.MedallistN, 0), 2)      AS MedHeightCompletenessPct,
                ROUND(100.0 * a.MedWeightN / NULLIF(a.MedallistN, 0), 2)      AS MedWeightCompletenessPct,
                a.AgePctAll, a.AgePctMedallist,
                a.HeightPctAll, a.HeightPctMedallist,
                a.WeightPctAll, a.WeightPctMedallist,
                mq.*, aq.*,
                CASE WHEN a.MedallistN < 30 OR a.MedHeightN < 30 OR a.MedWeightN < 30 THEN 1 ELSE 0 END AS IsLowSampleSize,
                CASE
                    WHEN LEAST(a.MedHeightN, a.MedWeightN, a.MedAgeN) = 0 OR a.MedallistN = 0 THEN 'No Data (N=0)'
                    WHEN LEAST(a.MedHeightN, a.MedWeightN, a.MedAgeN) < 15 THEN 'Insufficient (N<15)'
                    WHEN LEAST(a.MedHeightN, a.MedWeightN, a.MedAgeN) < 30 THEN 'Caution (15<=N<30)'
                    ELSE 'Reliable (N>=30)'
                END AS ReliabilityTier
            FROM Agg a
            CROSS JOIN MedQ mq
            CROSS JOIN AllQ aq
            """,
            [
                sport, sex, from_year, to_year,
                age, age, age, age,
                height_cm, height_cm, height_cm, height_cm,
                weight_kg, weight_kg, weight_kg, weight_kg,
                sport, sex, from_year, to_year, age, height_cm, weight_kg,
            ],
        )
        return rows[0] if rows else None

    def get_cohort_biometrics(
        self,
        sport: str,
        sex: str,
        from_year: int,
        to_year: int,
    ) -> list[dict[str, Any]]:
        return self._query_dicts(
            """
            SELECT Age, HeightCm, WeightKg, CohortGroup
            FROM dw.vw_AthleteSportProfileDeduplicated
            WHERE Sport = ? AND Sex = ? AND GamesYear BETWEEN ? AND ?
            """,
            [sport, sex, from_year, to_year],
        )

    def get_parity_statement(
        self,
        season: str,
        from_year: int,
        to_year: int,
        sport: str | None = None,
    ) -> list[dict[str, Any]]:
        sport_filter = None if sport in (None, "", "All") else sport
        return self._query_dicts(
            """
            WITH SportGamesParity AS (
                SELECT
                    g.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal, e.Sport,
                    SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) AS WomenEntered,
                    SUM(CASE WHEN a.Sex = 'M' THEN 1 ELSE 0 END) AS MenEntered,
                    COUNT(*) AS TotalEntered,
                    COUNT(DISTINCT CASE WHEN a.Sex = 'F' THEN f.AthleteKey END) AS DistinctWomenAthletes,
                    COUNT(DISTINCT CASE WHEN a.Sex = 'M' THEN f.AthleteKey END) AS DistinctMenAthletes,
                    COUNT(DISTINCT CASE WHEN a.Sex = 'F' THEN f.EventKey END) AS WomenEventsOpen,
                    COUNT(DISTINCT CASE WHEN a.Sex = 'M' THEN f.EventKey END) AS MenEventsOpen,
                    COUNT(DISTINCT f.EventKey) AS TotalEventsHeld
                FROM dw.FactResult f
                JOIN dw.DimGames   g ON f.GamesKey   = g.GamesKey
                JOIN dw.DimEvent   e ON f.EventKey   = e.EventKey
                JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
                WHERE g.Season = ?
                  AND (? IS NULL OR e.Sport = ?)
                GROUP BY g.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal, e.Sport
            ),
            WithLag AS (
                SELECT
                    *,
                    ROUND(100.0 * WomenEntered / NULLIF(TotalEntered, 0), 2) AS WomenSharePct,
                    LAG(ROUND(100.0 * WomenEntered / NULLIF(TotalEntered, 0), 2))
                        OVER (PARTITION BY Season, Sport ORDER BY GamesYear) AS PrevGamesWomenSharePct,
                    LAG(WomenEventsOpen)
                        OVER (PARTITION BY Season, Sport ORDER BY GamesYear) AS PrevGamesWomenEventsOpen
                FROM SportGamesParity
            )
            SELECT
                GamesKey, GamesName, GamesYear, Season, SeasonOrdinal, Sport,
                WomenEntered, MenEntered, TotalEntered,
                DistinctWomenAthletes, DistinctMenAthletes,
                WomenSharePct, WomenEventsOpen, MenEventsOpen, TotalEventsHeld,
                PrevGamesWomenSharePct,
                ROUND(WomenSharePct - PrevGamesWomenSharePct, 2) AS ShareChangePctPts,
                (WomenEventsOpen - PrevGamesWomenEventsOpen) AS WomenEventsDelta
            FROM WithLag
            WHERE GamesYear BETWEEN ? AND ?
            ORDER BY GamesYear, Sport
            """,
            [season, sport_filter, sport_filter, from_year, to_year],
        )

    def get_parity_drillthrough(
        self,
        season: str,
        games_year: int,
        sport: str,
    ) -> list[dict[str, Any]]:
        return self._query_dicts(
            """
            SELECT
                g.GamesName, g.GamesYear, g.Season, e.Sport, e.EventName,
                e.EventGenderCategory, e.IsTeamEvent,
                SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) AS WomenEntered,
                SUM(CASE WHEN a.Sex = 'M' THEN 1 ELSE 0 END) AS MenEntered,
                COUNT(*) AS TotalEntered,
                COUNT(DISTINCT f.NOCKey) AS ParticipatingNOCs,
                ROUND(100.0 * SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS WomenSharePct
            FROM dw.FactResult f
            JOIN dw.DimGames   g ON f.GamesKey   = g.GamesKey
            JOIN dw.DimEvent   e ON f.EventKey   = e.EventKey
            JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
            WHERE g.Season = ? AND g.GamesYear = ? AND e.Sport = ?
            GROUP BY g.GamesName, g.GamesYear, g.Season, e.Sport, e.EventName, e.EventGenderCategory, e.IsTeamEvent
            ORDER BY e.EventName
            """,
            [season, games_year, sport],
        )

    def get_medal_concentration(
        self,
        season: str,
        medal_scope: str,
    ) -> list[dict[str, Any]]:
        return self._query_dicts(
            """
            WITH Participating AS (
                SELECT g.GamesKey, g.GamesName, g.GamesYear, g.Season, g.HostCity,
                       COUNT(DISTINCT f.NOCKey) AS DistinctParticipatingNOCs
                FROM dw.FactResult f
                JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
                WHERE g.Season = ?
                GROUP BY g.GamesKey, g.GamesName, g.GamesYear, g.Season, g.HostCity
            ),
            NocMedals AS (
                SELECT m.GamesKey, m.GamesYear, m.NOCKey, m.NOCCode, COUNT(*) AS MedalCount
                FROM dw.vw_TeamDeduplicatedMedals m
                WHERE m.Season = ? AND (? = 'ALL' OR m.MedalType = 'Gold')
                GROUP BY m.GamesKey, m.GamesYear, m.NOCKey, m.NOCCode
            ),
            FirstWin AS (
                SELECT NOCKey, MIN(GamesYear) AS FirstWinYearInScope FROM NocMedals GROUP BY NOCKey
            ),
            Ranked AS (
                SELECT
                    nm.GamesKey, nm.GamesYear, nm.NOCKey, nm.NOCCode, nm.MedalCount,
                    SUM(nm.MedalCount) OVER (PARTITION BY nm.GamesKey) AS TotalMedals,
                    ROW_NUMBER() OVER (PARTITION BY nm.GamesKey ORDER BY nm.MedalCount DESC, nm.NOCCode ASC) AS NocRank,
                    CASE WHEN fw.FirstWinYearInScope = nm.GamesYear THEN 1 ELSE 0 END AS IsFirstWinInWindow
                FROM NocMedals nm
                JOIN FirstWin fw ON nm.NOCKey = fw.NOCKey
            ),
            Conc AS (
                SELECT
                    GamesKey,
                    COUNT(*) AS DistinctMedallingNOCs,
                    MAX(TotalMedals) AS TotalDeduplicatedMedals,
                    SUM(CASE WHEN NocRank <= 5 THEN MedalCount ELSE 0 END) AS Top5MedalCount,
                    ROUND(100.0 * SUM(CASE WHEN NocRank <= 5 THEN MedalCount ELSE 0 END) / NULLIF(MAX(TotalMedals), 0), 2) AS Top5SharePct,
                    ROUND(SUM(POWER(100.0 * MedalCount / NULLIF(TotalMedals, 0), 2)), 2) AS HHI_10000,
                    ROUND(SUM(POWER(1.0 * MedalCount / NULLIF(TotalMedals, 0), 2)), 5) AS HHI_Unit,
                    SUM(IsFirstWinInWindow) AS FirstTimeWindowMedallingNOCs
                FROM Ranked
                GROUP BY GamesKey
            )
            SELECT
                p.GamesKey, p.GamesName, p.GamesYear, p.Season, p.HostCity, ? AS MedalScope,
                p.DistinctParticipatingNOCs,
                COALESCE(c.DistinctMedallingNOCs, 0) AS DistinctMedallingNOCs,
                COALESCE(c.TotalDeduplicatedMedals, 0) AS TotalDeduplicatedMedals,
                COALESCE(c.Top5MedalCount, 0) AS Top5MedalCount,
                COALESCE(c.Top5SharePct, 0.0) AS Top5SharePct,
                COALESCE(c.HHI_10000, 0.0) AS HHI_10000,
                COALESCE(c.HHI_Unit, 0.0) AS HHI_Unit,
                ROUND(CASE WHEN c.HHI_Unit > 0 THEN 1.0 / c.HHI_Unit ELSE 0.0 END, 2) AS EffectiveMedallingNations,
                ROUND(100.0 * COALESCE(c.DistinctMedallingNOCs, 0) / NULLIF(p.DistinctParticipatingNOCs, 0), 2) AS NOCMedalConversionPct,
                COALESCE(c.FirstTimeWindowMedallingNOCs, 0) AS FirstTimeWindowMedallingNOCs,
                ROUND(100.0 * COALESCE(c.FirstTimeWindowMedallingNOCs, 0) / NULLIF(c.DistinctMedallingNOCs, 0), 2) AS FirstTimeMedallistSharePct
            FROM Participating p
            LEFT JOIN Conc c ON p.GamesKey = c.GamesKey
            ORDER BY p.GamesYear
            """,
            [season, season, medal_scope, medal_scope],
        )

    def get_top_noc_hierarchy(
        self,
        season: str,
        games_year: int,
        medal_scope: str,
        top_n: int = 10,
    ) -> list[dict[str, Any]]:
        return self._query_dicts(
            """
            WITH NocCounts AS (
                SELECT
                    m.GamesYear, m.GamesName, m.NOCCode, m.RegionName,
                    SUM(CASE WHEN m.MedalType = 'Gold' THEN 1 ELSE 0 END) AS GoldMedals,
                    SUM(CASE WHEN m.MedalType = 'Silver' THEN 1 ELSE 0 END) AS SilverMedals,
                    SUM(CASE WHEN m.MedalType = 'Bronze' THEN 1 ELSE 0 END) AS BronzeMedals,
                    COUNT(*) AS TotalMedals
                FROM dw.vw_TeamDeduplicatedMedals m
                WHERE m.Season = ? AND m.GamesYear = ? AND (? = 'ALL' OR m.MedalType = 'Gold')
                GROUP BY m.GamesYear, m.GamesName, m.NOCCode, m.RegionName
            ),
            WithShare AS (
                SELECT *,
                       SUM(TotalMedals) OVER () AS GamesTotalMedals,
                       ROW_NUMBER() OVER (ORDER BY TotalMedals DESC, GoldMedals DESC, NOCCode ASC) AS NocRank
                FROM NocCounts
            )
            SELECT
                NocRank, GamesYear, GamesName, NOCCode, RegionName,
                GoldMedals, SilverMedals, BronzeMedals, TotalMedals,
                ROUND(100.0 * TotalMedals / NULLIF(GamesTotalMedals, 0), 2) AS MedalSharePct
            FROM WithShare
            ORDER BY NocRank
            LIMIT ?
            """,
            [season, games_year, medal_scope, top_n],
        )

    def get_quality_audit(self) -> dict[str, Any]:
        rules = self._query_dicts("SELECT * FROM dq.DataQualityAudit ORDER BY RuleCode")
        missingness = self._query_dicts("""
            SELECT Sport, DecadeLabel, DecadeStartYear, InAnalysisScope, TotalRows,
                   MissingAgePct, MissingHeightPct, MissingWeightPct
            FROM dq.MissingnessBySportDecade
            WHERE TotalRows >= 50
            ORDER BY Sport, DecadeStartYear
        """)
        # Compute column profile summary cleanly
        profiles = self._query_dicts("""
            WITH Base AS (
                SELECT
                    CASE WHEN Year BETWEEN 1996 AND 2016 THEN '1996-2016' ELSE 'Pre-1996' END AS _scope,
                    ID, Name, Sex, Age, Height, Weight, Team, NOC, Games, Year, Season, City, Sport, Event, Medal
                FROM stg.RawAthleteEvents
            ),
            Scopes AS (
                SELECT 'Full Staging' AS ScopeLabel, * FROM Base
                UNION ALL
                SELECT '1996-2016' AS ScopeLabel, * FROM Base WHERE _scope = '1996-2016'
            )
            SELECT ScopeLabel, 'ID' AS ColumnName, 'INT' AS DataTypeExpected, COUNT(*) AS TotalRows, COUNT(*) - COUNT(ID) AS NullCount, ROUND(100.0*(COUNT(*)-COUNT(ID))/COUNT(*),3) AS NullPct, COUNT(DISTINCT ID) AS DistinctCount, CAST(MIN(ID) AS VARCHAR) AS MinValue, CAST(MAX(ID) AS VARCHAR) AS MaxValue FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Sex', 'CHAR(1)', COUNT(*), COUNT(*) - COUNT(Sex), ROUND(100.0*(COUNT(*)-COUNT(Sex))/COUNT(*),3), COUNT(DISTINCT Sex), MIN(Sex), MAX(Sex) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Age', 'TINYINT', COUNT(*), COUNT(*) - COUNT(Age), ROUND(100.0*(COUNT(*)-COUNT(Age))/COUNT(*),3), COUNT(DISTINCT Age), CAST(MIN(Age) AS VARCHAR), CAST(MAX(Age) AS VARCHAR) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Height', 'DECIMAL(5,1)', COUNT(*), COUNT(*) - COUNT(Height), ROUND(100.0*(COUNT(*)-COUNT(Height))/COUNT(*),3), COUNT(DISTINCT Height), CAST(MIN(Height) AS VARCHAR), CAST(MAX(Height) AS VARCHAR) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Weight', 'DECIMAL(5,1)', COUNT(*), COUNT(*) - COUNT(Weight), ROUND(100.0*(COUNT(*)-COUNT(Weight))/COUNT(*),3), COUNT(DISTINCT Weight), CAST(MIN(Weight) AS VARCHAR), CAST(MAX(Weight) AS VARCHAR) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'NOC', 'CHAR(3)', COUNT(*), COUNT(*) - COUNT(NOC), ROUND(100.0*(COUNT(*)-COUNT(NOC))/COUNT(*),3), COUNT(DISTINCT NOC), MIN(NOC), MAX(NOC) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Sport', 'NVARCHAR(100)', COUNT(*), COUNT(*) - COUNT(Sport), ROUND(100.0*(COUNT(*)-COUNT(Sport))/COUNT(*),3), COUNT(DISTINCT Sport), MIN(Sport), MAX(Sport) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Event', 'NVARCHAR(256)', COUNT(*), COUNT(*) - COUNT(Event), ROUND(100.0*(COUNT(*)-COUNT(Event))/COUNT(*),3), COUNT(DISTINCT Event), MIN(Event), MAX(Event) FROM Scopes GROUP BY ScopeLabel
            UNION ALL SELECT ScopeLabel, 'Medal', 'VARCHAR(16)', COUNT(*), COUNT(*) - COUNT(Medal), ROUND(100.0*(COUNT(*)-COUNT(Medal))/COUNT(*),3), COUNT(DISTINCT Medal), MIN(Medal), MAX(Medal) FROM Scopes GROUP BY ScopeLabel
            ORDER BY ScopeLabel, ColumnName
        """)
        return {
            "rules": rules,
            "column_profiles": profiles,
            "missingness": missingness,
        }
