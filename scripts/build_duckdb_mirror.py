"""Builds the portable DuckDB star-schema mirror (data/processed/podium_pathway.duckdb)
matching PodiumPathwayDB (SQL Server) 1:1, and verifies numerical parity against
SQL Server LocalDB when available.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_ATHLETE_CSV = ROOT_DIR / "data" / "raw" / "athlete_events.csv"
RAW_NOC_CSV = ROOT_DIR / "data" / "raw" / "noc_regions.csv"
DUCKDB_PATH = ROOT_DIR / "data" / "processed" / "podium_pathway.duckdb"


def build_duckdb() -> None:
    if not RAW_ATHLETE_CSV.exists() or not RAW_NOC_CSV.exists():
        raise FileNotFoundError("Missing raw CSVs. Run scripts/download_data.py first.")

    DUCKDB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()

    con = duckdb.connect(str(DUCKDB_PATH))
    try:
        con.execute("CREATE SCHEMA stg; CREATE SCHEMA dq; CREATE SCHEMA dw; CREATE SCHEMA rpt;")

        # Load raw CSVs identically to SQL Server staging
        raw_df = pd.read_csv(RAW_ATHLETE_CSV, na_values=["NA"], keep_default_na=True)
        for col in ["NOC", "Season", "Sport", "Event", "City", "Games", "Team", "Sex", "Medal"]:
            raw_df[col] = raw_df[col].astype("string").str.strip()
        raw_df["NOC"] = raw_df["NOC"].str.upper()

        noc_df = pd.read_csv(RAW_NOC_CSV)
        noc_df["NOC"] = noc_df["NOC"].astype("string").str.strip().str.upper()

        con.register("raw_df_view", raw_df)
        con.register("noc_df_view", noc_df)

        con.execute("CREATE TABLE stg.RawAthleteEvents AS SELECT * FROM raw_df_view;")
        con.execute("CREATE TABLE stg.RawNocRegions AS SELECT * FROM noc_df_view;")

        # Build dimensions matching sql/04_build_star_schema.sql
        con.execute("""
            CREATE TABLE dw.DimGames AS
            WITH d AS (
                SELECT DISTINCT
                    Games AS GamesName,
                    CAST(Year AS SMALLINT) AS GamesYear,
                    Season,
                    City AS HostCity
                FROM stg.RawAthleteEvents
                WHERE Year BETWEEN 1996 AND 2016
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY GamesYear, Season) AS GamesKey,
                GamesName,
                GamesYear,
                Season,
                HostCity,
                ROW_NUMBER() OVER (PARTITION BY Season ORDER BY GamesYear) AS SeasonOrdinal
            FROM d
            ORDER BY GamesYear, Season;
        """)

        con.execute("""
            CREATE TABLE dw.DimNOC AS
            WITH s AS (
                SELECT DISTINCT CAST(NOC AS VARCHAR) AS NOCCode
                FROM stg.RawAthleteEvents
                WHERE Year BETWEEN 1996 AND 2016
            ),
            r AS (
                SELECT NOC AS NOCCode, MAX(COALESCE(region, NOC)) AS RegionName, MAX(notes) AS Notes
                FROM stg.RawNocRegions
                GROUP BY NOC
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY s.NOCCode) AS NOCKey,
                s.NOCCode,
                CASE WHEN s.NOCCode = 'SGP' THEN 'Singapore' ELSE COALESCE(r.RegionName, s.NOCCode) END AS RegionName,
                CASE WHEN s.NOCCode = 'SGP' THEN 'ISO/IOC code SGP mapped to Singapore (SIN in noc_regions.csv)' ELSE r.Notes END AS Notes
            FROM s
            LEFT JOIN r ON s.NOCCode = r.NOCCode
            ORDER BY s.NOCCode;
        """)

        con.execute("""
            CREATE TABLE dw.DimEvent AS
            WITH ScopeEvents AS (
                SELECT DISTINCT
                    Sport,
                    Event AS EventName,
                    CASE
                        WHEN Event LIKE '%Women%' THEN 'Women'
                        WHEN Event LIKE '%Men%' THEN 'Men'
                        ELSE 'Mixed'
                    END AS EventGenderCategory
                FROM stg.RawAthleteEvents
                WHERE Year BETWEEN 1996 AND 2016
            ),
            MedallistGroupSizes AS (
                SELECT Event, Games, NOC, Medal, COUNT(*) AS RosterCount
                FROM stg.RawAthleteEvents
                WHERE Year BETWEEN 1996 AND 2016 AND Medal IS NOT NULL
                GROUP BY Event, Games, NOC, Medal
            ),
            EventTeamFlag AS (
                SELECT Event, CASE WHEN MIN(RosterCount) >= 2 THEN 1 ELSE 0 END AS IsTeamEvent
                FROM MedallistGroupSizes
                GROUP BY Event
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY e.Sport, e.EventName) AS EventKey,
                e.Sport,
                e.EventName,
                e.EventGenderCategory,
                COALESCE(
                    f.IsTeamEvent,
                    CASE
                        WHEN e.EventName LIKE '%Team%' OR e.EventName LIKE '%Relay%'
                          OR e.EventName LIKE '%Doubles%' OR e.EventName LIKE '%Duet%'
                          OR e.EventName LIKE '%Pair%' THEN 1
                        ELSE 0
                    END
                ) AS IsTeamEvent
            FROM ScopeEvents e
            LEFT JOIN EventTeamFlag f ON e.EventName = f.Event
            ORDER BY e.Sport, e.EventName;
        """)

        # Privacy-by-design: Athlete Name omitted
        con.execute("""
            CREATE TABLE dw.DimAthlete AS
            SELECT
                ROW_NUMBER() OVER (ORDER BY CAST(ID AS INT)) AS AthleteKey,
                CAST(ID AS INT) AS SourceAthleteID,
                MAX(Sex) AS Sex
            FROM stg.RawAthleteEvents
            WHERE Year BETWEEN 1996 AND 2016
            GROUP BY CAST(ID AS INT)
            ORDER BY SourceAthleteID;
        """)

        con.execute("""
            CREATE TABLE dw.FactResult AS
            WITH StagedScope AS (
                SELECT
                    CAST(s.ID AS INT) AS SourceAthleteID,
                    s.Games,
                    s.NOC AS NOCCode,
                    s.Event,
                    CAST(s.Age AS SMALLINT) AS Age,
                    CAST(s.Height AS DOUBLE) AS HeightCm,
                    CAST(s.Weight AS DOUBLE) AS WeightKg,
                    CASE
                        WHEN s.Height > 0 AND s.Weight > 0
                        THEN ROUND(s.Weight / POWER(s.Height / 100.0, 2), 2)
                        ELSE NULL
                    END AS Bmi,
                    CASE WHEN s.Medal IN ('Gold','Silver','Bronze') THEN s.Medal ELSE 'Non-medal' END AS MedalType,
                    CASE WHEN s.Medal IN ('Gold','Silver','Bronze') THEN 1 ELSE 0 END AS IsMedallist,
                    CASE s.Medal WHEN 'Gold' THEN 3 WHEN 'Silver' THEN 2 WHEN 'Bronze' THEN 1 ELSE 0 END AS MedalRank,
                    COALESCE(s.Team, 'Unknown') AS TeamName,
                    ROW_NUMBER() OVER (PARTITION BY CAST(s.ID AS INT), s.Games ORDER BY s.Event) AS AthleteGamesEventSeq
                FROM stg.RawAthleteEvents s
                WHERE s.Year BETWEEN 1996 AND 2016
            )
            SELECT
                ROW_NUMBER() OVER () AS ResultKey,
                a.AthleteKey,
                e.EventKey,
                g.GamesKey,
                n.NOCKey,
                st.Age,
                st.HeightCm,
                st.WeightKg,
                st.Bmi,
                st.MedalType,
                st.IsMedallist,
                st.MedalRank,
                st.TeamName,
                CASE
                    WHEN st.Bmi IS NOT NULL AND (st.Bmi < 13.0 OR (st.Bmi > 50.0 AND e.EventName NOT LIKE '%Heavyweight%'))
                    THEN 1 ELSE 0
                END AS IsImplausibleBiometric,
                st.AthleteGamesEventSeq
            FROM StagedScope st
            JOIN dw.DimAthlete a ON st.SourceAthleteID = a.SourceAthleteID
            JOIN dw.DimEvent   e ON st.Event = e.EventName
            JOIN dw.DimGames   g ON st.Games = g.GamesName
            JOIN dw.DimNOC     n ON st.NOCCode = n.NOCCode;
        """)

        # Analytical views matching sql/05 and sql/06
        con.execute("""
            CREATE VIEW dw.vw_TeamDeduplicatedMedals AS
            SELECT
                f.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal,
                f.EventKey, e.Sport, e.EventName, e.IsTeamEvent,
                f.NOCKey, n.NOCCode, n.RegionName, f.MedalType, f.MedalRank,
                COUNT(*) AS WinningAthletesCount
            FROM dw.FactResult f
            JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
            JOIN dw.DimEvent e ON f.EventKey = e.EventKey
            JOIN dw.DimNOC   n ON f.NOCKey   = n.NOCKey
            WHERE f.IsMedallist = 1 AND e.IsTeamEvent = 1
            GROUP BY f.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal,
                     f.EventKey, e.Sport, e.EventName, e.IsTeamEvent,
                     f.NOCKey, n.NOCCode, n.RegionName, f.MedalType, f.MedalRank
            UNION ALL
            SELECT
                f.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal,
                f.EventKey, e.Sport, e.EventName, e.IsTeamEvent,
                f.NOCKey, n.NOCCode, n.RegionName, f.MedalType, f.MedalRank,
                1 AS WinningAthletesCount
            FROM dw.FactResult f
            JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
            JOIN dw.DimEvent e ON f.EventKey = e.EventKey
            JOIN dw.DimNOC   n ON f.NOCKey   = n.NOCKey
            WHERE f.IsMedallist = 1 AND e.IsTeamEvent = 0;
        """)

        con.execute("""
            CREATE VIEW dw.vw_AthleteSportProfileDeduplicated AS
            SELECT
                f.AthleteKey, a.SourceAthleteID, a.Sex, e.Sport, f.GamesKey, g.GamesYear, g.Season,
                MAX(f.Age) AS Age,
                MAX(f.HeightCm) AS HeightCm,
                MAX(f.WeightKg) AS WeightKg,
                MAX(f.Bmi) AS Bmi,
                MAX(f.IsMedallist) AS IsMedallist,
                MAX(f.MedalRank) AS BestMedalRank,
                CASE WHEN MAX(f.IsMedallist) = 1 THEN 'Medallist' ELSE 'Non-medallist' END AS CohortGroup,
                COUNT(*) AS EventsEnteredInSportGames
            FROM dw.FactResult f
            JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
            JOIN dw.DimEvent   e ON f.EventKey   = e.EventKey
            JOIN dw.DimGames   g ON f.GamesKey   = g.GamesKey
            WHERE f.IsImplausibleBiometric = 0
            GROUP BY f.AthleteKey, a.SourceAthleteID, a.Sex, e.Sport, f.GamesKey, g.GamesYear, g.Season;
        """)

        con.execute("""
            CREATE VIEW dw.vw_BenchmarkMedallistVsNonMedallist AS
            SELECT
                Sport, Sex, CohortGroup,
                COUNT(*) AS SampleSize,
                COUNT(Age) AS AgeSampleSize,
                COUNT(HeightCm) AS HeightSampleSize,
                COUNT(WeightKg) AS WeightSampleSize,
                ROUND(100.0 * COUNT(Age) / NULLIF(COUNT(*), 0), 2) AS AgeCompletenessPct,
                ROUND(100.0 * COUNT(HeightCm) / NULLIF(COUNT(*), 0), 2) AS HeightCompletenessPct,
                ROUND(100.0 * COUNT(WeightKg) / NULLIF(COUNT(*), 0), 2) AS WeightCompletenessPct,
                ROUND(QUANTILE_CONT(Age, 0.25), 2) AS AgeP25,
                ROUND(QUANTILE_CONT(Age, 0.50), 2) AS AgeMedian,
                ROUND(QUANTILE_CONT(Age, 0.75), 2) AS AgeP75,
                ROUND(QUANTILE_CONT(HeightCm, 0.25), 2) AS HeightP25,
                ROUND(QUANTILE_CONT(HeightCm, 0.50), 2) AS HeightMedian,
                ROUND(QUANTILE_CONT(HeightCm, 0.75), 2) AS HeightP75,
                ROUND(QUANTILE_CONT(WeightKg, 0.25), 2) AS WeightP25,
                ROUND(QUANTILE_CONT(WeightKg, 0.50), 2) AS WeightMedian,
                ROUND(QUANTILE_CONT(WeightKg, 0.75), 2) AS WeightP75
            FROM dw.vw_AthleteSportProfileDeduplicated
            GROUP BY Sport, Sex, CohortGroup;
        """)

        con.execute("""
            CREATE TABLE dq.MissingnessBySportDecade AS
            WITH Decades AS (
                SELECT
                    Sport,
                    CAST(FLOOR(Year / 10.0) * 10 AS INT) AS DecadeStartYear,
                    CONCAT(CAST(CAST(FLOOR(Year / 10.0) * 10 AS INT) AS VARCHAR), 's') AS DecadeLabel,
                    CASE WHEN Year BETWEEN 1996 AND 2016 THEN 1 ELSE 0 END AS InAnalysisScope,
                    Age, Height, Weight
                FROM stg.RawAthleteEvents
                WHERE Year IS NOT NULL
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY Sport, DecadeStartYear) AS MissingID,
                Sport,
                DecadeLabel,
                DecadeStartYear,
                MAX(InAnalysisScope) AS InAnalysisScope,
                COUNT(*) AS TotalRows,
                SUM(CASE WHEN Age IS NULL THEN 1 ELSE 0 END) AS MissingAgeCnt,
                ROUND(100.0 * SUM(CASE WHEN Age IS NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS MissingAgePct,
                SUM(CASE WHEN Height IS NULL THEN 1 ELSE 0 END) AS MissingHeightCnt,
                ROUND(100.0 * SUM(CASE WHEN Height IS NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS MissingHeightPct,
                SUM(CASE WHEN Weight IS NULL THEN 1 ELSE 0 END) AS MissingWeightCnt,
                ROUND(100.0 * SUM(CASE WHEN Weight IS NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS MissingWeightPct
            FROM Decades
            GROUP BY Sport, DecadeLabel, DecadeStartYear;
        """)

        # DataQualityAudit mirror
        def _scalar(query: str) -> int:
            rows = con.execute(query).fetchall()
            return int(rows[0][0]) if rows else 0

        full_cnt = _scalar("SELECT COUNT(*) FROM stg.RawAthleteEvents")
        scope_cnt = _scalar("SELECT COUNT(*) FROM dw.FactResult")
        audit_rows = [
            ("DQ-001", "Scope Exclusion", "Year", "Full Staging (1896-2016)",
             "Historical rows outside Atlanta 1996 to Rio 2016 (Year < 1996).",
             _scalar("SELECT COUNT(*) FROM stg.RawAthleteEvents WHERE Year < 1996 OR Year > 2016"),
             full_cnt, "Preserved in staging; excluded from analytical dw.* star schema."),
            ("DQ-002", "Missingness", "Age", "Analysis Scope (1996-2016)",
             "Athlete-event rows with missing Age (raw literal NA) in 1996-2016.",
             _scalar("SELECT COUNT(*) FROM dw.FactResult WHERE Age IS NULL"),
             scope_cnt, "Stored as NULL in dw.FactResult; excluded from Age quantile calculations."),
            ("DQ-003", "Missingness", "Height", "Analysis Scope (1996-2016)",
             "Athlete-event rows with missing Height (cm) in 1996-2016.",
             _scalar("SELECT COUNT(*) FROM dw.FactResult WHERE HeightCm IS NULL"),
             scope_cnt, "Stored as NULL; completeness % surfaced alongside every benchmark."),
            ("DQ-004", "Missingness", "Weight", "Analysis Scope (1996-2016)",
             "Athlete-event rows with missing Weight (kg) in 1996-2016.",
             _scalar("SELECT COUNT(*) FROM dw.FactResult WHERE WeightKg IS NULL"),
             scope_cnt, "Stored as NULL; completeness % surfaced alongside every benchmark."),
            ("DQ-005", "Implausible Biometrics", "Age", "Full Staging (1896-2016)",
             "Extreme Age outside plausible modern range (< 12 or > 75 years; historical range 10-97).",
             _scalar("SELECT COUNT(*) FROM stg.RawAthleteEvents WHERE Age < 12 OR Age > 75"),
             full_cnt, "All 1996-2016 rows fall inside 12-71; pre-1996 art/coxswain extremes remain out of scope."),
            ("DQ-006", "Implausible Biometrics", "Height", "Analysis Scope (1996-2016)",
             "Height outside [130, 230] cm or Weight outside [28, 220] kg in 1996-2016.",
             _scalar("SELECT COUNT(*) FROM dw.FactResult WHERE HeightCm < 130 OR HeightCm > 230 OR WeightKg < 28 OR WeightKg > 220"),
             scope_cnt, "Zero rows violate broad physical bounds (verified 133-226 cm, 28-214 kg)."),
            ("DQ-007", "Implausible Biometrics (BMI)", "Weight/Height", "Analysis Scope (1996-2016)",
             "Non-heavyweight athlete-events with implausible BMI (< 13 or > 50 kg/m2, e.g. 30 kg Volleyball, 175 kg Half-Middleweight Judo).",
             _scalar("SELECT COUNT(*) FROM dw.FactResult WHERE IsImplausibleBiometric = 1"),
             scope_cnt, "Flagged IsImplausibleBiometric = 1 in dw.FactResult; excluded from physical benchmarks but retained in parity counts."),
            ("DQ-008", "Multi-Event Multiplicity", "ID, Games", "Analysis Scope (1996-2016)",
             "Athlete-event rows belonging to athletes who entered >= 2 events within the same Olympic Games.",
             _scalar("""
                 SELECT COUNT(*) FROM (
                     SELECT AthleteKey, GamesKey, COUNT(*) OVER (PARTITION BY AthleteKey, GamesKey) AS c
                     FROM dw.FactResult
                 ) t WHERE c > 1
             """),
             scope_cnt, "Retained in FactResult for event participation; deduplicated to 1 profile per (Athlete, Sport, Games) in physical benchmarks."),
            ("DQ-009", "Referential Mapping", "NOC", "Analysis Scope (1996-2016)",
             "NOC codes in athlete_events absent from companion noc_regions.csv (specifically SGP vs SIN).",
             _scalar("""
                 SELECT COUNT(*) FROM stg.RawAthleteEvents s
                 LEFT JOIN stg.RawNocRegions r ON s.NOC = r.NOC
                 WHERE s.Year BETWEEN 1996 AND 2016 AND r.NOC IS NULL
             """),
             scope_cnt, "Enriched dw.DimNOC with explicit fallback mapping (SGP -> Singapore)."),
            ("DQ-010", "Privacy & PII Governance", "Name", "Analysis Scope (1996-2016)",
             "Personal athlete names present in staging source records.",
             scope_cnt, scope_cnt, "Excluded from dw.DimAthlete and all analytical views/APIs; aggregated strictly to Sport, Sex, Games, and NOC."),
        ]
        audit_df = pd.DataFrame(
            [
                {
                    "AuditID": idx + 1,
                    "RuleCode": r[0],
                    "RuleCategory": r[1],
                    "ColumnName": r[2],
                    "ScopeLabel": r[3],
                    "RuleDescription": r[4],
                    "AffectedRowCount": int(r[5]),
                    "ScopeTotalRows": int(r[6]),
                    "AffectedPct": round(100.0 * r[5] / r[6], 3),
                    "ActionTaken": r[7],
                }
                for idx, r in enumerate(audit_rows)
            ]
        )
        con.register("audit_df_view", audit_df)
        con.execute("CREATE TABLE dq.DataQualityAudit AS SELECT * FROM audit_df_view;")

        counts = {
            "StagedRows": full_cnt,
            "FactResultRows": scope_cnt,
            "DeduplicatedNOCMedals": _scalar("SELECT COUNT(*) FROM dw.vw_TeamDeduplicatedMedals"),
            "DeduplicatedProfiles": _scalar("SELECT COUNT(*) FROM dw.vw_AthleteSportProfileDeduplicated"),
            "DimGames": _scalar("SELECT COUNT(*) FROM dw.DimGames"),
            "DimNOC": _scalar("SELECT COUNT(*) FROM dw.DimNOC"),
            "DimEvent": _scalar("SELECT COUNT(*) FROM dw.DimEvent"),
            "DimAthlete": _scalar("SELECT COUNT(*) FROM dw.DimAthlete"),
        }
        print("DuckDB Mirror built:", json.dumps(counts, indent=2))
    finally:
        con.close()


def verify_sqlserver_parity() -> None:
    try:
        import pyodbc
    except ImportError:
        print("pyodbc not installed; skipping SQL Server parity check.")
        return

    conn_str = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=(localdb)\\MSSQLLocalDB;"
        "DATABASE=PodiumPathwayDB;"
        "Trusted_Connection=yes;"
    )
    try:
        sql_conn = pyodbc.connect(conn_str, timeout=5)
    except Exception as exc:
        print(f"SQL Server LocalDB unreachable ({exc}); skipping live parity check.")
        return

    duck_conn = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        checks = [
            ("FactResult count", "SELECT COUNT(*) FROM dw.FactResult"),
            ("Deduplicated NOC medals", "SELECT COUNT(*) FROM dw.vw_TeamDeduplicatedMedals"),
            ("Deduplicated Athlete-Sport-Games", "SELECT COUNT(*) FROM dw.vw_AthleteSportProfileDeduplicated"),
            ("DimEvent Team count", "SELECT SUM(CAST(IsTeamEvent AS INT)) FROM dw.DimEvent"),
        ]
        for label, query in checks:
            sql_val = sql_conn.execute(query).fetchone()[0]
            duck_val = duck_conn.execute(query).fetchall()[0][0]
            assert sql_val == duck_val, f"Parity mismatch on {label}: SQL={sql_val}, Duck={duck_val}"
            print(f"PARITY OK [{label}]: {sql_val} == {duck_val}")

        # Verify Rowing F Medallist Median Height/Weight/Age parity
        sql_row = sql_conn.execute("""
            SELECT SampleSize, AgeMedian, HeightMedian, WeightMedian
            FROM dw.vw_BenchmarkMedallistVsNonMedallist
            WHERE Sport = 'Rowing' AND Sex = 'F' AND CohortGroup = 'Medallist'
        """).fetchone()
        duck_row = duck_conn.execute("""
            SELECT SampleSize, AgeMedian, HeightMedian, WeightMedian
            FROM dw.vw_BenchmarkMedallistVsNonMedallist
            WHERE Sport = 'Rowing' AND Sex = 'F' AND CohortGroup = 'Medallist'
        """).fetchall()[0]
        assert tuple(float(x) for x in sql_row) == tuple(float(x) for x in duck_row), (
            f"Quantile parity mismatch: SQL={sql_row} vs Duck={duck_row}"
        )
        print(f"PARITY OK [Rowing F Medallist quantiles]: {tuple(float(x) for x in sql_row)}")
    finally:
        sql_conn.close()
        duck_conn.close()


if __name__ == "__main__":
    build_duckdb()
    verify_sqlserver_parity()
    sys.exit(0)
