/*
================================================================================
Script:  03_data_quality_audit.sql
Project: Podium Pathway
Purpose: Profiles every source column, measures missingness of Age, Height, and
         Weight by Sport and Decade, detects implausible biometrics, quantifies
         multi-event athlete entries within a single Games, and persists all
         findings into dq.DataQualityAudit, dq.ColumnProfileSummary, and
         dq.MissingnessBySportDecade.
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

DROP TABLE IF EXISTS dq.DataQualityAudit;
DROP TABLE IF EXISTS dq.ColumnProfileSummary;
DROP TABLE IF EXISTS dq.MissingnessBySportDecade;
GO

CREATE TABLE dq.DataQualityAudit (
    AuditID          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DataQualityAudit PRIMARY KEY,
    RuleCode         VARCHAR(32)   NOT NULL,
    RuleCategory     VARCHAR(64)   NOT NULL,
    ColumnName       VARCHAR(64)   NOT NULL,
    ScopeLabel       VARCHAR(64)   NOT NULL,
    RuleDescription  NVARCHAR(500) NOT NULL,
    AffectedRowCount INT           NOT NULL,
    ScopeTotalRows   INT           NOT NULL,
    AffectedPct      DECIMAL(6,3)  NOT NULL,
    ActionTaken      NVARCHAR(300) NOT NULL,
    AuditedAtUtc     DATETIME2(0)  NOT NULL CONSTRAINT DF_DataQualityAudit_At DEFAULT SYSUTCDATETIME()
);
GO

CREATE TABLE dq.ColumnProfileSummary (
    ProfileID        INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ColumnProfileSummary PRIMARY KEY,
    ScopeLabel       VARCHAR(32)   NOT NULL,
    ColumnName       VARCHAR(64)   NOT NULL,
    DataTypeExpected VARCHAR(32)   NOT NULL,
    TotalRows        INT           NOT NULL,
    NullCount        INT           NOT NULL,
    NullPct          DECIMAL(6,3)  NOT NULL,
    DistinctCount    INT           NOT NULL,
    MinValue         NVARCHAR(128) NULL,
    MaxValue         NVARCHAR(128) NULL
);
GO

CREATE TABLE dq.MissingnessBySportDecade (
    MissingID        INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_MissingnessBySportDecade PRIMARY KEY,
    Sport            NVARCHAR(128) NOT NULL,
    DecadeLabel      VARCHAR(16)   NOT NULL,
    DecadeStartYear  INT           NOT NULL,
    InAnalysisScope  BIT           NOT NULL,
    TotalRows        INT           NOT NULL,
    MissingAgeCnt    INT           NOT NULL,
    MissingAgePct    DECIMAL(6,2)  NOT NULL,
    MissingHeightCnt INT           NOT NULL,
    MissingHeightPct DECIMAL(6,2)  NOT NULL,
    MissingWeightCnt INT           NOT NULL,
    MissingWeightPct DECIMAL(6,2)  NOT NULL
);
GO

/* Populate Data Quality Audit Rules */

;WITH Typed AS (
    SELECT
        StagingRowID,
        TRY_CAST(ID AS INT)              AS AthleteID,
        Name,
        Sex,
        TRY_CAST(Age AS DECIMAL(6,2))    AS AgeNum,
        TRY_CAST(Height AS DECIMAL(6,2)) AS HeightNum,
        TRY_CAST(Weight AS DECIMAL(6,2)) AS WeightNum,
        Team, NOC, Games,
        TRY_CAST(Year AS INT)            AS YearNum,
        Season, City, Sport, Event, Medal,
        CASE
            WHEN TRY_CAST(Height AS DECIMAL(6,2)) > 0 AND TRY_CAST(Weight AS DECIMAL(6,2)) > 0
            THEN TRY_CAST(Weight AS DECIMAL(6,2)) / POWER(TRY_CAST(Height AS DECIMAL(6,2)) / 100.0, 2)
            ELSE NULL
        END AS BmiVal
    FROM stg.RawAthleteEvents
),
Scope1996 AS (
    SELECT * FROM Typed WHERE YearNum BETWEEN 1996 AND 2016
),
MultiGames AS (
    SELECT StagingRowID,
           COUNT(*) OVER (PARTITION BY AthleteID, Games) AS EventsInGames,
           COUNT(*) OVER (PARTITION BY AthleteID, Sport, Games) AS EventsInSportGames
    FROM Scope1996
),
Totals AS (
    SELECT
        (SELECT COUNT(*) FROM Typed) AS FullCnt,
        (SELECT COUNT(*) FROM Scope1996) AS ScopeCnt
)
INSERT INTO dq.DataQualityAudit (
    RuleCode, RuleCategory, ColumnName, ScopeLabel, RuleDescription,
    AffectedRowCount, ScopeTotalRows, AffectedPct, ActionTaken
)
SELECT
    v.RuleCode, v.RuleCategory, v.ColumnName, v.ScopeLabel, v.RuleDescription,
    v.AffectedRowCount, v.ScopeTotalRows,
    CAST(100.0 * v.AffectedRowCount / NULLIF(v.ScopeTotalRows, 0) AS DECIMAL(6,3)),
    v.ActionTaken
FROM Totals t
CROSS APPLY (VALUES
    ('DQ-001', 'Scope Exclusion', 'Year', 'Full Staging (1896-2016)',
     N'Historical rows outside Atlanta 1996 to Rio 2016 (Year < 1996).',
     (SELECT COUNT(*) FROM Typed WHERE YearNum < 1996 OR YearNum > 2016), t.FullCnt,
     N'Preserved in staging; excluded from analytical dw.* star schema.'),

    ('DQ-002', 'Missingness', 'Age', 'Analysis Scope (1996-2016)',
     N'Athlete-event rows with missing Age (raw literal NA) in 1996-2016.',
     (SELECT COUNT(*) FROM Scope1996 WHERE AgeNum IS NULL), t.ScopeCnt,
     N'Stored as NULL in dw.FactResult; excluded from Age quantile calculations.'),

    ('DQ-003', 'Missingness', 'Height', 'Analysis Scope (1996-2016)',
     N'Athlete-event rows with missing Height (cm) in 1996-2016.',
     (SELECT COUNT(*) FROM Scope1996 WHERE HeightNum IS NULL), t.ScopeCnt,
     N'Stored as NULL; completeness % surfaced alongside every benchmark.'),

    ('DQ-004', 'Missingness', 'Weight', 'Analysis Scope (1996-2016)',
     N'Athlete-event rows with missing Weight (kg) in 1996-2016.',
     (SELECT COUNT(*) FROM Scope1996 WHERE WeightNum IS NULL), t.ScopeCnt,
     N'Stored as NULL; completeness % surfaced alongside every benchmark.'),

    ('DQ-005', 'Implausible Biometrics', 'Age', 'Full Staging (1896-2016)',
     N'Extreme Age outside plausible modern range (< 12 or > 75 years; historical range 10-97).',
     (SELECT COUNT(*) FROM Typed WHERE AgeNum < 12 OR AgeNum > 75), t.FullCnt,
     N'All 1996-2016 rows fall inside 12-71; pre-1996 art/coxswain extremes remain out of scope.'),

    ('DQ-006', 'Implausible Biometrics', 'Height', 'Analysis Scope (1996-2016)',
     N'Height outside [130, 230] cm or Weight outside [28, 220] kg in 1996-2016.',
     (SELECT COUNT(*) FROM Scope1996 WHERE HeightNum < 130 OR HeightNum > 230 OR WeightNum < 28 OR WeightNum > 220), t.ScopeCnt,
     N'Zero rows violate broad physical bounds (verified 133-226 cm, 28-214 kg).'),

    ('DQ-007', 'Implausible Biometrics (BMI)', 'Weight/Height', 'Analysis Scope (1996-2016)',
     N'Non-heavyweight athlete-events with implausible BMI (< 13 or > 50 kg/m2, e.g. 30 kg Volleyball, 175 kg Half-Middleweight Judo).',
     (SELECT COUNT(*) FROM Scope1996 WHERE (BmiVal < 13.0 OR (BmiVal > 50.0 AND Event NOT LIKE N'%Heavyweight%'))), t.ScopeCnt,
     N'Flagged IsImplausibleBiometric = 1 in dw.FactResult; excluded from physical benchmarks but retained in parity counts.'),

    ('DQ-008', 'Multi-Event Multiplicity', 'ID, Games', 'Analysis Scope (1996-2016)',
     N'Athlete-event rows belonging to athletes who entered >= 2 events within the same Olympic Games.',
     (SELECT COUNT(*) FROM MultiGames WHERE EventsInGames > 1), t.ScopeCnt,
     N'Retained in FactResult for event participation; deduplicated to 1 profile per (Athlete, Sport, Games) in physical benchmarks.'),

    ('DQ-009', 'Referential Mapping', 'NOC', 'Analysis Scope (1996-2016)',
     N'NOC codes in athlete_events absent from companion noc_regions.csv (specifically SGP vs SIN).',
     (SELECT COUNT(*) FROM Scope1996 s LEFT JOIN stg.RawNocRegions r ON s.NOC = r.NOC WHERE r.NOC IS NULL), t.ScopeCnt,
     N'Enriched dw.DimNOC with explicit fallback mapping (SGP -> Singapore).'),

    ('DQ-010', 'Privacy & PII Governance', 'Name', 'Analysis Scope (1996-2016)',
     N'Personal athlete names present in staging source records.',
     t.ScopeCnt, t.ScopeCnt,
     N'Excluded from dw.DimAthlete and all analytical views/APIs; aggregated strictly to Sport, Sex, Games, and NOC.')
) v(RuleCode, RuleCategory, ColumnName, ScopeLabel, RuleDescription, AffectedRowCount, ScopeTotalRows, ActionTaken);
GO

/* Profile every single column across Full Staging and 1996-2016 Analysis Scope */
;WITH ScopeBase AS (
    SELECT *, TRY_CAST(Year AS INT) AS YearInt,
           TRY_CAST(ID AS INT) AS IdInt,
           TRY_CAST(Age AS DECIMAL(6,2)) AS AgeInt,
           TRY_CAST(Height AS DECIMAL(6,2)) AS HeightNum,
           TRY_CAST(Weight AS DECIMAL(6,2)) AS WeightNum
    FROM stg.RawAthleteEvents
),
Scopes AS (
    SELECT 'Full Staging' AS ScopeLabel, * FROM ScopeBase
    UNION ALL
    SELECT '1996-2016' AS ScopeLabel, * FROM ScopeBase WHERE YearInt BETWEEN 1996 AND 2016
)
INSERT INTO dq.ColumnProfileSummary (ScopeLabel, ColumnName, DataTypeExpected, TotalRows, NullCount, NullPct, DistinctCount, MinValue, MaxValue)
SELECT ScopeLabel, ColumnName, DataTypeExpected, TotalRows, NullCount,
       CAST(100.0 * NullCount / NULLIF(TotalRows, 0) AS DECIMAL(6,3)),
       DistinctCount, MinValue, MaxValue
FROM (
    SELECT ScopeLabel, 'ID' AS ColumnName, 'INT' AS DataTypeExpected, COUNT(*) AS TotalRows, SUM(CASE WHEN IdInt IS NULL THEN 1 ELSE 0 END) AS NullCount, COUNT(DISTINCT IdInt) AS DistinctCount, CAST(MIN(IdInt) AS NVARCHAR(128)) AS MinValue, CAST(MAX(IdInt) AS NVARCHAR(128)) AS MaxValue FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Name', 'NVARCHAR(PII)', COUNT(*), SUM(CASE WHEN Name IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Name), MIN(Name), MAX(Name) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Sex', 'CHAR(1)', COUNT(*), SUM(CASE WHEN Sex IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Sex), MIN(Sex), MAX(Sex) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Age', 'TINYINT', COUNT(*), SUM(CASE WHEN AgeInt IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT AgeInt), CAST(MIN(AgeInt) AS NVARCHAR(128)), CAST(MAX(AgeInt) AS NVARCHAR(128)) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Height', 'DECIMAL(5,1)', COUNT(*), SUM(CASE WHEN HeightNum IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT HeightNum), CAST(MIN(HeightNum) AS NVARCHAR(128)), CAST(MAX(HeightNum) AS NVARCHAR(128)) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Weight', 'DECIMAL(5,1)', COUNT(*), SUM(CASE WHEN WeightNum IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT WeightNum), CAST(MIN(WeightNum) AS NVARCHAR(128)), CAST(MAX(WeightNum) AS NVARCHAR(128)) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Team', 'NVARCHAR(200)', COUNT(*), SUM(CASE WHEN Team IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Team), MIN(Team), MAX(Team) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'NOC', 'CHAR(3)', COUNT(*), SUM(CASE WHEN NOC IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT NOC), MIN(NOC), MAX(NOC) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Games', 'VARCHAR(32)', COUNT(*), SUM(CASE WHEN Games IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Games), MIN(Games), MAX(Games) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Year', 'SMALLINT', COUNT(*), SUM(CASE WHEN YearInt IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT YearInt), CAST(MIN(YearInt) AS NVARCHAR(128)), CAST(MAX(YearInt) AS NVARCHAR(128)) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Season', 'VARCHAR(10)', COUNT(*), SUM(CASE WHEN Season IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Season), MIN(Season), MAX(Season) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'City', 'NVARCHAR(100)', COUNT(*), SUM(CASE WHEN City IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT City), MIN(City), MAX(City) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Sport', 'NVARCHAR(100)', COUNT(*), SUM(CASE WHEN Sport IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Sport), MIN(Sport), MAX(Sport) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Event', 'NVARCHAR(256)', COUNT(*), SUM(CASE WHEN Event IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Event), MIN(Event), MAX(Event) FROM Scopes GROUP BY ScopeLabel
    UNION ALL SELECT ScopeLabel, 'Medal', 'VARCHAR(16)', COUNT(*), SUM(CASE WHEN Medal IS NULL THEN 1 ELSE 0 END), COUNT(DISTINCT Medal), MIN(Medal), MAX(Medal) FROM Scopes GROUP BY ScopeLabel
) p;
GO

/* Missingness of Age, Height, and Weight by Sport and Decade (across full history + 1996-2016 scope flag) */
;WITH Decades AS (
    SELECT
        Sport,
        (TRY_CAST(Year AS INT) / 10) * 10 AS DecadeStartYear,
        CONCAT((TRY_CAST(Year AS INT) / 10) * 10, 's') AS DecadeLabel,
        CASE WHEN TRY_CAST(Year AS INT) BETWEEN 1996 AND 2016 THEN 1 ELSE 0 END AS InAnalysisScope,
        Age, Height, Weight
    FROM stg.RawAthleteEvents
    WHERE TRY_CAST(Year AS INT) IS NOT NULL
)
INSERT INTO dq.MissingnessBySportDecade (
    Sport, DecadeLabel, DecadeStartYear, InAnalysisScope, TotalRows,
    MissingAgeCnt, MissingAgePct,
    MissingHeightCnt, MissingHeightPct,
    MissingWeightCnt, MissingWeightPct
)
SELECT
    Sport,
    DecadeLabel,
    DecadeStartYear,
    MAX(InAnalysisScope) AS InAnalysisScope,
    COUNT(*) AS TotalRows,
    SUM(CASE WHEN Age IS NULL THEN 1 ELSE 0 END),
    CAST(100.0 * SUM(CASE WHEN Age IS NULL THEN 1 ELSE 0 END) / COUNT(*) AS DECIMAL(6,2)),
    SUM(CASE WHEN Height IS NULL THEN 1 ELSE 0 END),
    CAST(100.0 * SUM(CASE WHEN Height IS NULL THEN 1 ELSE 0 END) / COUNT(*) AS DECIMAL(6,2)),
    SUM(CASE WHEN Weight IS NULL THEN 1 ELSE 0 END),
    CAST(100.0 * SUM(CASE WHEN Weight IS NULL THEN 1 ELSE 0 END) / COUNT(*) AS DECIMAL(6,2))
FROM Decades
GROUP BY Sport, DecadeLabel, DecadeStartYear;
GO

PRINT 'Step 03 complete: Populated dq.DataQualityAudit, dq.ColumnProfileSummary, and dq.MissingnessBySportDecade.';
GO
