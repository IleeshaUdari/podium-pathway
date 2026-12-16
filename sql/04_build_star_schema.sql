/*
================================================================================
Script:  04_build_star_schema.sql
Project: Podium Pathway
Purpose: Transforms Atlanta 1996 - Rio 2016 staging records into a normalized
         Kimball star schema inside schema [dw]:
           - dw.DimGames   (11 Olympic editions: 6 Summer, 5 Winter in 1996-2016)
           - dw.DimNOC     (National Olympic Committees + region lookup)
           - dw.DimEvent   (Sport, Event, EventGenderCategory, IsTeamEvent)
           - dw.DimAthlete (Surrogate key + SourceAthleteID + Sex; PII Name excluded)
           - dw.FactResult (Grain: one athlete per event per Games)
         Enforces PKs, FKs, UNIQUE constraints, CHECK constraints, and covering
         analytical indexes.
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

/* Drop dependent views/tables cleanly for idempotent rebuilds */
DROP VIEW IF EXISTS dw.vw_TeamDeduplicatedMedals;
DROP VIEW IF EXISTS dw.vw_AthleteSportProfileDeduplicated;
DROP VIEW IF EXISTS dw.vw_BenchmarkMedallistVsNonMedallist;
DROP VIEW IF EXISTS dw.vw_BenchmarkAllParticipants;
DROP VIEW IF EXISTS dw.vw_DataCompletenessBySportDecade;
DROP VIEW IF EXISTS dw.vw_SportPhysicalSeparationSummary;
GO

DROP TABLE IF EXISTS dw.FactResult;
DROP TABLE IF EXISTS dw.DimAthlete;
DROP TABLE IF EXISTS dw.DimEvent;
DROP TABLE IF EXISTS dw.DimNOC;
DROP TABLE IF EXISTS dw.DimGames;
GO

/* 1. DimGames */
CREATE TABLE dw.DimGames (
    GamesKey      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimGames PRIMARY KEY,
    GamesName     VARCHAR(32)       NOT NULL CONSTRAINT UQ_DimGames_Name UNIQUE,
    GamesYear     SMALLINT          NOT NULL CONSTRAINT CK_DimGames_Year CHECK (GamesYear BETWEEN 1996 AND 2016),
    Season        VARCHAR(10)       NOT NULL CONSTRAINT CK_DimGames_Season CHECK (Season IN ('Summer', 'Winter')),
    HostCity      NVARCHAR(100)     NOT NULL,
    SeasonOrdinal SMALLINT          NOT NULL
);
GO

/* 2. DimNOC */
CREATE TABLE dw.DimNOC (
    NOCKey     INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimNOC PRIMARY KEY,
    NOCCode    CHAR(3)           NOT NULL CONSTRAINT UQ_DimNOC_Code UNIQUE,
    RegionName NVARCHAR(128)     NOT NULL,
    Notes      NVARCHAR(256)     NULL
);
GO

/* 3. DimEvent */
CREATE TABLE dw.DimEvent (
    EventKey            INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimEvent PRIMARY KEY,
    Sport               NVARCHAR(100)     NOT NULL,
    EventName           NVARCHAR(256)     NOT NULL CONSTRAINT UQ_DimEvent_Name UNIQUE,
    EventGenderCategory VARCHAR(10)       NOT NULL CONSTRAINT CK_DimEvent_Gender CHECK (EventGenderCategory IN ('Women', 'Men', 'Mixed')),
    IsTeamEvent         BIT               NOT NULL
);
GO

/* 4. DimAthlete (Privacy-by-design: Athlete Name intentionally omitted) */
CREATE TABLE dw.DimAthlete (
    AthleteKey      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimAthlete PRIMARY KEY,
    SourceAthleteID INT               NOT NULL CONSTRAINT UQ_DimAthlete_SourceID UNIQUE,
    Sex             CHAR(1)           NOT NULL CONSTRAINT CK_DimAthlete_Sex CHECK (Sex IN ('M', 'F'))
);
GO

/* 5. FactResult */
CREATE TABLE dw.FactResult (
    ResultKey            BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_FactResult PRIMARY KEY,
    AthleteKey           INT                  NOT NULL CONSTRAINT FK_FactResult_Athlete FOREIGN KEY REFERENCES dw.DimAthlete(AthleteKey),
    EventKey             INT                  NOT NULL CONSTRAINT FK_FactResult_Event   FOREIGN KEY REFERENCES dw.DimEvent(EventKey),
    GamesKey             INT                  NOT NULL CONSTRAINT FK_FactResult_Games   FOREIGN KEY REFERENCES dw.DimGames(GamesKey),
    NOCKey               INT                  NOT NULL CONSTRAINT FK_FactResult_NOC     FOREIGN KEY REFERENCES dw.DimNOC(NOCKey),
    Age                  TINYINT              NULL CONSTRAINT CK_FactResult_Age    CHECK (Age IS NULL OR (Age BETWEEN 10 AND 90)),
    HeightCm             DECIMAL(5,1)         NULL CONSTRAINT CK_FactResult_Height CHECK (HeightCm IS NULL OR (HeightCm BETWEEN 100.0 AND 250.0)),
    WeightKg             DECIMAL(5,1)         NULL CONSTRAINT CK_FactResult_Weight CHECK (WeightKg IS NULL OR (WeightKg BETWEEN 20.0 AND 250.0)),
    Bmi                  DECIMAL(5,2)         NULL,
    MedalType            VARCHAR(10)          NOT NULL CONSTRAINT CK_FactResult_MedalType CHECK (MedalType IN ('Gold', 'Silver', 'Bronze', 'Non-medal')),
    IsMedallist          BIT                  NOT NULL,
    MedalRank            TINYINT              NOT NULL CONSTRAINT CK_FactResult_MedalRank CHECK (MedalRank BETWEEN 0 AND 3),
    TeamName             NVARCHAR(150)        NOT NULL,
    IsImplausibleBiometric BIT                NOT NULL,
    AthleteGamesEventSeq SMALLINT             NOT NULL
);
GO

/* Load DimGames (chronological within season) */
;WITH DistinctGames AS (
    SELECT DISTINCT
        Games AS GamesName,
        CAST(Year AS SMALLINT) AS GamesYear,
        Season,
        City AS HostCity
    FROM stg.RawAthleteEvents
    WHERE TRY_CAST(Year AS INT) BETWEEN 1996 AND 2016
)
INSERT INTO dw.DimGames (GamesName, GamesYear, Season, HostCity, SeasonOrdinal)
SELECT
    GamesName,
    GamesYear,
    Season,
    HostCity,
    ROW_NUMBER() OVER (PARTITION BY Season ORDER BY GamesYear) AS SeasonOrdinal
FROM DistinctGames
ORDER BY GamesYear, Season;
GO

/* Load DimNOC (combining noc_regions lookup with explicit SGP fallback) */
;WITH ScopeNOCs AS (
    SELECT DISTINCT CAST(NOC AS CHAR(3)) AS NOCCode
    FROM stg.RawAthleteEvents
    WHERE TRY_CAST(Year AS INT) BETWEEN 1996 AND 2016
),
RegionLookup AS (
    SELECT
        CAST(NOC AS CHAR(3)) AS NOCCode,
        MAX(COALESCE(region, NOC)) AS RegionName,
        MAX(notes) AS Notes
    FROM stg.RawNocRegions
    GROUP BY CAST(NOC AS CHAR(3))
)
INSERT INTO dw.DimNOC (NOCCode, RegionName, Notes)
SELECT
    s.NOCCode,
    CASE
        WHEN s.NOCCode = 'SGP' THEN N'Singapore'
        ELSE COALESCE(r.RegionName, s.NOCCode)
    END AS RegionName,
    CASE
        WHEN s.NOCCode = 'SGP' THEN N'ISO/IOC code SGP mapped to Singapore (SIN in noc_regions.csv)'
        ELSE r.Notes
    END AS Notes
FROM ScopeNOCs s
LEFT JOIN RegionLookup r ON s.NOCCode = r.NOCCode
ORDER BY s.NOCCode;
GO

/*
  Load DimEvent
  Team-event rule:
  An event is classified as IsTeamEvent = 1 when the minimum medallist roster size
  across all (Games, NOC, Medal) groups is >= 2. This cleanly identifies doubles,
  pairs, relays, crews, and team sports while preserving tied individual events
  (e.g., 2000 Swimming Men's 50m Freestyle Gold tie, Athletics 100m tie) as individual.
*/
;WITH ScopeEvents AS (
    SELECT DISTINCT
        Sport,
        Event AS EventName,
        CASE
            WHEN Event LIKE N'%Women%' THEN 'Women'
            WHEN Event LIKE N'%Men%'   THEN 'Men'
            ELSE 'Mixed'
        END AS EventGenderCategory
    FROM stg.RawAthleteEvents
    WHERE TRY_CAST(Year AS INT) BETWEEN 1996 AND 2016
),
MedallistGroupSizes AS (
    SELECT
        Event,
        Games,
        NOC,
        Medal,
        COUNT(*) AS RosterCount
    FROM stg.RawAthleteEvents
    WHERE TRY_CAST(Year AS INT) BETWEEN 1996 AND 2016
      AND Medal IS NOT NULL
    GROUP BY Event, Games, NOC, Medal
),
EventTeamFlag AS (
    SELECT
        Event,
        CASE WHEN MIN(RosterCount) >= 2 THEN 1 ELSE 0 END AS IsTeamEvent
    FROM MedallistGroupSizes
    GROUP BY Event
)
INSERT INTO dw.DimEvent (Sport, EventName, EventGenderCategory, IsTeamEvent)
SELECT
    e.Sport,
    e.EventName,
    e.EventGenderCategory,
    COALESCE(
        f.IsTeamEvent,
        CASE
            WHEN e.EventName LIKE N'%Team%' OR e.EventName LIKE N'%Relay%'
              OR e.EventName LIKE N'%Doubles%' OR e.EventName LIKE N'%Duet%'
              OR e.EventName LIKE N'%Pair%' THEN 1
            ELSE 0
        END
    ) AS IsTeamEvent
FROM ScopeEvents e
LEFT JOIN EventTeamFlag f ON e.EventName = f.Event
ORDER BY e.Sport, e.EventName;
GO

/* Load DimAthlete (no names!) */
;WITH DistinctAthletes AS (
    SELECT
        CAST(ID AS INT) AS SourceAthleteID,
        MAX(CAST(Sex AS CHAR(1))) AS Sex
    FROM stg.RawAthleteEvents
    WHERE TRY_CAST(Year AS INT) BETWEEN 1996 AND 2016
    GROUP BY CAST(ID AS INT)
)
INSERT INTO dw.DimAthlete (SourceAthleteID, Sex)
SELECT SourceAthleteID, Sex
FROM DistinctAthletes
ORDER BY SourceAthleteID;
GO

/* Load FactResult */
;WITH StagedScope AS (
    SELECT
        CAST(s.ID AS INT) AS SourceAthleteID,
        s.Games,
        CAST(s.NOC AS CHAR(3)) AS NOCCode,
        s.Event,
        CAST(TRY_CAST(s.Age AS DECIMAL(5,1)) AS TINYINT) AS Age,
        TRY_CAST(s.Height AS DECIMAL(5,1)) AS HeightCm,
        TRY_CAST(s.Weight AS DECIMAL(5,1)) AS WeightKg,
        CASE
            WHEN TRY_CAST(s.Height AS DECIMAL(5,1)) > 0 AND TRY_CAST(s.Weight AS DECIMAL(5,1)) > 0
            THEN CAST(TRY_CAST(s.Weight AS DECIMAL(5,1)) / POWER(TRY_CAST(s.Height AS DECIMAL(5,1)) / 100.0, 2) AS DECIMAL(5,2))
            ELSE NULL
        END AS Bmi,
        CASE
            WHEN s.Medal IN (N'Gold', N'Silver', N'Bronze') THEN CAST(s.Medal AS VARCHAR(10))
            ELSE 'Non-medal'
        END AS MedalType,
        CASE WHEN s.Medal IN (N'Gold', N'Silver', N'Bronze') THEN CAST(1 AS BIT) ELSE CAST(0 AS BIT) END AS IsMedallist,
        CASE s.Medal
            WHEN N'Gold'   THEN CAST(3 AS TINYINT)
            WHEN N'Silver' THEN CAST(2 AS TINYINT)
            WHEN N'Bronze' THEN CAST(1 AS TINYINT)
            ELSE CAST(0 AS TINYINT)
        END AS MedalRank,
        COALESCE(s.Team, N'Unknown') AS TeamName,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(s.ID AS INT), s.Games
            ORDER BY s.Event, s.StagingRowID
        ) AS AthleteGamesEventSeq
    FROM stg.RawAthleteEvents s
    WHERE TRY_CAST(s.Year AS INT) BETWEEN 1996 AND 2016
)
INSERT INTO dw.FactResult (
    AthleteKey, EventKey, GamesKey, NOCKey,
    Age, HeightCm, WeightKg, Bmi,
    MedalType, IsMedallist, MedalRank, TeamName,
    IsImplausibleBiometric, AthleteGamesEventSeq
)
SELECT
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
        WHEN st.Bmi IS NOT NULL AND (
            st.Bmi < 13.0 OR (st.Bmi > 50.0 AND e.EventName NOT LIKE N'%Heavyweight%')
        ) THEN CAST(1 AS BIT)
        ELSE CAST(0 AS BIT)
    END AS IsImplausibleBiometric,
    CAST(st.AthleteGamesEventSeq AS SMALLINT)
FROM StagedScope st
INNER JOIN dw.DimAthlete a ON st.SourceAthleteID = a.SourceAthleteID
INNER JOIN dw.DimEvent   e ON st.Event = e.EventName
INNER JOIN dw.DimGames   g ON st.Games = g.GamesName
INNER JOIN dw.DimNOC     n ON st.NOCCode = n.NOCCode;
GO

/* Covering indexes for Task 1 benchmarking and Task 2 parity/concentration queries */
CREATE NONCLUSTERED INDEX IX_FactResult_Event_Games
    ON dw.FactResult (EventKey, GamesKey)
    INCLUDE (AthleteKey, NOCKey, Age, HeightCm, WeightKg, MedalType, IsMedallist, MedalRank, IsImplausibleBiometric);
GO

CREATE NONCLUSTERED INDEX IX_FactResult_Games_NOC_Medal
    ON dw.FactResult (GamesKey, NOCKey, IsMedallist)
    INCLUDE (EventKey, AthleteKey, MedalType, MedalRank);
GO

CREATE NONCLUSTERED INDEX IX_FactResult_Athlete_Games
    ON dw.FactResult (AthleteKey, GamesKey)
    INCLUDE (EventKey, Age, HeightCm, WeightKg, IsMedallist, MedalRank, IsImplausibleBiometric);
GO

DECLARE @FactRows INT = (SELECT COUNT(*) FROM dw.FactResult);
PRINT CONCAT('Step 04 complete: Loaded ', @FactRows, ' rows into dw.FactResult star schema.');
IF @FactRows <> 102643
    THROW 50002, 'Unexpected dw.FactResult row count (expected 102643 for 1996-2016).', 1;
GO
