/*
================================================================================
Script:  08_task2_report_procedures.sql
Project: Podium Pathway
Purpose: Task 2 reporting stored procedures & views supporting Power BI Report
         Builder (.rdl) and FastAPI analytical endpoints:
           1) rpt.usp_CascadingFilterOptions  (Season -> Games -> Sport)
           2) rpt.usp_ParityStatement         (Gender parity + LAG change + events)
           3) rpt.usp_ParityEventDrillthrough (Event-level entry counts per Sport & Games)
           4) rpt.usp_MedalConcentration      (HHI, Top-5 Share, Medalling NOCs + Openness)
           5) rpt.usp_TopNOCHierarchy         (Top NOCs breakdown per Games)
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

/* 1. Cascading parameters for Report Builder & Frontend */
CREATE OR ALTER PROCEDURE rpt.usp_CascadingFilterOptions
    @Season NVARCHAR(16) = NULL,
    @FromYear INT        = NULL,
    @ToYear   INT        = NULL
AS
BEGIN
    SET NOCOUNT ON;

    /* Result Set 1: Available Games for Season */
    SELECT DISTINCT
        g.GamesKey,
        g.GamesName,
        g.GamesYear,
        g.Season,
        g.HostCity
    FROM dw.DimGames g
    WHERE (@Season IS NULL OR @Season = 'All' OR g.Season = @Season)
    ORDER BY g.GamesYear, g.Season;

    /* Result Set 2: Available Sports for Season & Year Range */
    SELECT DISTINCT
        e.Sport
    FROM dw.FactResult f
    INNER JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
    INNER JOIN dw.DimEvent e ON f.EventKey = e.EventKey
    WHERE (@Season   IS NULL OR @Season = 'All' OR g.Season = @Season)
      AND (@FromYear IS NULL OR g.GamesYear >= @FromYear)
      AND (@ToYear   IS NULL OR g.GamesYear <= @ToYear)
    ORDER BY e.Sport;
END;
GO

/*
  2. Task 2 Report 1: Gender Parity Statement
  Shows per Games & Sport:
    - WomenEntered, MenEntered, TotalEntered (athlete-event entries; also distinct athletes)
    - WomenSharePct
    - WomenEventsOpen, MenEventsOpen (events with >=1 woman / >=1 man entered)
    - PrevGamesWomenSharePct, ShareChangePctPts (using LAG() over SeasonOrdinal)
  Supports multi-sport CSV or NULL/'All' for Report Builder parameters.
*/
CREATE OR ALTER PROCEDURE rpt.usp_ParityStatement
    @Season   VARCHAR(10)   = 'Summer',
    @FromYear INT           = 1996,
    @ToYear   INT           = 2016,
    @Sport    NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    ;WITH SportGamesParity AS (
        SELECT
            g.GamesKey,
            g.GamesName,
            g.GamesYear,
            g.Season,
            g.SeasonOrdinal,
            e.Sport,
            SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) AS WomenEntered,
            SUM(CASE WHEN a.Sex = 'M' THEN 1 ELSE 0 END) AS MenEntered,
            COUNT(*) AS TotalEntered,
            COUNT(DISTINCT CASE WHEN a.Sex = 'F' THEN f.AthleteKey END) AS DistinctWomenAthletes,
            COUNT(DISTINCT CASE WHEN a.Sex = 'M' THEN f.AthleteKey END) AS DistinctMenAthletes,
            COUNT(DISTINCT CASE WHEN a.Sex = 'F' THEN f.EventKey END) AS WomenEventsOpen,
            COUNT(DISTINCT CASE WHEN a.Sex = 'M' THEN f.EventKey END) AS MenEventsOpen,
            COUNT(DISTINCT f.EventKey) AS TotalEventsHeld
        FROM dw.FactResult f
        INNER JOIN dw.DimGames   g ON f.GamesKey   = g.GamesKey
        INNER JOIN dw.DimEvent   e ON f.EventKey   = e.EventKey
        INNER JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
        WHERE g.Season = @Season
          AND (@Sport IS NULL OR @Sport = '' OR @Sport = 'All' OR e.Sport = @Sport)
        GROUP BY
            g.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal, e.Sport
    ),
    WithLag AS (
        SELECT
            *,
            CAST(100.0 * WomenEntered / NULLIF(TotalEntered, 0) AS DECIMAL(6,2)) AS WomenSharePct,
            LAG(CAST(100.0 * WomenEntered / NULLIF(TotalEntered, 0) AS DECIMAL(6,2)))
                OVER (PARTITION BY Season, Sport ORDER BY GamesYear) AS PrevGamesWomenSharePct,
            LAG(WomenEventsOpen)
                OVER (PARTITION BY Season, Sport ORDER BY GamesYear) AS PrevGamesWomenEventsOpen
        FROM SportGamesParity
    )
    SELECT
        GamesKey,
        GamesName,
        GamesYear,
        Season,
        SeasonOrdinal,
        Sport,
        WomenEntered,
        MenEntered,
        TotalEntered,
        DistinctWomenAthletes,
        DistinctMenAthletes,
        WomenSharePct,
        WomenEventsOpen,
        MenEventsOpen,
        TotalEventsHeld,
        PrevGamesWomenSharePct,
        CAST(WomenSharePct - PrevGamesWomenSharePct AS DECIMAL(6,2)) AS ShareChangePctPts,
        (WomenEventsOpen - PrevGamesWomenEventsOpen) AS WomenEventsDelta
    FROM WithLag
    WHERE GamesYear BETWEEN @FromYear AND @ToYear
    ORDER BY GamesYear, Sport;
END;
GO

/*
  3. Task 2 Drill-Through Detail Report: Event-level entries & gender share
*/
CREATE OR ALTER PROCEDURE rpt.usp_ParityEventDrillthrough
    @Season    VARCHAR(10),
    @GamesYear INT,
    @Sport     NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        g.GamesName,
        g.GamesYear,
        g.Season,
        e.Sport,
        e.EventName,
        e.EventGenderCategory,
        e.IsTeamEvent,
        SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) AS WomenEntered,
        SUM(CASE WHEN a.Sex = 'M' THEN 1 ELSE 0 END) AS MenEntered,
        COUNT(*) AS TotalEntered,
        COUNT(DISTINCT f.NOCKey) AS ParticipatingNOCs,
        CAST(100.0 * SUM(CASE WHEN a.Sex = 'F' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS DECIMAL(6,2)) AS WomenSharePct
    FROM dw.FactResult f
    INNER JOIN dw.DimGames   g ON f.GamesKey   = g.GamesKey
    INNER JOIN dw.DimEvent   e ON f.EventKey   = e.EventKey
    INNER JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
    WHERE g.Season    = @Season
      AND g.GamesYear = @GamesYear
      AND e.Sport     = @Sport
    GROUP BY
        g.GamesName, g.GamesYear, g.Season, e.Sport, e.EventName, e.EventGenderCategory, e.IsTeamEvent
    ORDER BY e.EventName;
END;
GO

/*
  4. Task 2 Report 2: Medal Concentration & Openness Audit
  Uses team-deduplicated NOC medals (dw.vw_TeamDeduplicatedMedals) so team
  rosters count as 1 NOC medal rather than inflating nation shares.
  @MedalScope: 'ALL' (Gold+Silver+Bronze) or 'GOLD' (Gold only).
  Includes custom Openness Metrics:
    - DistinctParticipatingNOCs (breadth of entry)
    - NOCMedalConversionPct = MedallingNOCs / ParticipatingNOCs * 100
    - FirstTimeWindowMedallingNOCs (NOCs winning their first medal in the 1996-2016 scope)
*/
CREATE OR ALTER PROCEDURE rpt.usp_MedalConcentration
    @Season     VARCHAR(10) = 'Summer',
    @MedalScope VARCHAR(10) = 'ALL'
AS
BEGIN
    SET NOCOUNT ON;

    IF @Season NOT IN ('Summer', 'Winter')
        THROW 50020, 'Parameter @Season must be ''Summer'' or ''Winter''.', 1;

    IF @MedalScope NOT IN ('ALL', 'GOLD')
        THROW 50021, 'Parameter @MedalScope must be ''ALL'' or ''GOLD''.', 1;

    ;WITH Participating AS (
        SELECT
            g.GamesKey,
            g.GamesName,
            g.GamesYear,
            g.Season,
            g.HostCity,
            g.SeasonOrdinal,
            COUNT(DISTINCT f.NOCKey) AS DistinctParticipatingNOCs
        FROM dw.FactResult f
        INNER JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
        WHERE g.Season = @Season
        GROUP BY g.GamesKey, g.GamesName, g.GamesYear, g.Season, g.HostCity, g.SeasonOrdinal
    ),
    NocMedals AS (
        SELECT
            m.GamesKey,
            m.GamesYear,
            m.NOCKey,
            m.NOCCode,
            COUNT(*) AS MedalCount
        FROM dw.vw_TeamDeduplicatedMedals m
        WHERE m.Season = @Season
          AND (@MedalScope = 'ALL' OR m.MedalType = 'Gold')
        GROUP BY m.GamesKey, m.GamesYear, m.NOCKey, m.NOCCode
    ),
    FirstWindowMedal AS (
        SELECT
            NOCKey,
            MIN(GamesYear) AS FirstWinYearInScope
        FROM NocMedals
        GROUP BY NOCKey
    ),
    RankedNocs AS (
        SELECT
            nm.GamesKey,
            nm.GamesYear,
            nm.NOCKey,
            nm.NOCCode,
            nm.MedalCount,
            SUM(nm.MedalCount) OVER (PARTITION BY nm.GamesKey) AS TotalMedals,
            ROW_NUMBER() OVER (PARTITION BY nm.GamesKey ORDER BY nm.MedalCount DESC, nm.NOCCode ASC) AS NocRank,
            CASE WHEN fw.FirstWinYearInScope = nm.GamesYear THEN 1 ELSE 0 END AS IsFirstWinInWindow
        FROM NocMedals nm
        INNER JOIN FirstWindowMedal fw ON nm.NOCKey = fw.NOCKey
    ),
    GamesConcentration AS (
        SELECT
            GamesKey,
            COUNT(*) AS DistinctMedallingNOCs,
            MAX(TotalMedals) AS TotalDeduplicatedMedals,
            SUM(CASE WHEN NocRank <= 5 THEN MedalCount ELSE 0 END) AS Top5MedalCount,
            CAST(100.0 * SUM(CASE WHEN NocRank <= 5 THEN MedalCount ELSE 0 END) / NULLIF(MAX(TotalMedals), 0) AS DECIMAL(6,2)) AS Top5SharePct,
            /* HHI (0 - 10,000 standard antitrust scale) and normalized 0-1 scale */
            CAST(SUM(POWER(100.0 * MedalCount / NULLIF(TotalMedals, 0), 2)) AS DECIMAL(8,2)) AS HHI_10000,
            CAST(SUM(POWER(1.0 * MedalCount / NULLIF(TotalMedals, 0), 2)) AS DECIMAL(8,5))   AS HHI_Unit,
            SUM(IsFirstWinInWindow) AS FirstTimeWindowMedallingNOCs
        FROM RankedNocs
        GROUP BY GamesKey
    )
    SELECT
        p.GamesKey,
        p.GamesName,
        p.GamesYear,
        p.Season,
        p.HostCity,
        @MedalScope AS MedalScope,
        p.DistinctParticipatingNOCs,
        COALESCE(c.DistinctMedallingNOCs, 0) AS DistinctMedallingNOCs,
        COALESCE(c.TotalDeduplicatedMedals, 0) AS TotalDeduplicatedMedals,
        COALESCE(c.Top5MedalCount, 0) AS Top5MedalCount,
        COALESCE(c.Top5SharePct, 0.00) AS Top5SharePct,
        COALESCE(c.HHI_10000, 0.00) AS HHI_10000,
        COALESCE(c.HHI_Unit, 0.00000) AS HHI_Unit,
        CAST(CASE WHEN c.HHI_Unit > 0 THEN 1.0 / c.HHI_Unit ELSE 0.0 END AS DECIMAL(6,2)) AS EffectiveMedallingNations,
        CAST(100.0 * COALESCE(c.DistinctMedallingNOCs, 0) / NULLIF(p.DistinctParticipatingNOCs, 0) AS DECIMAL(6,2)) AS NOCMedalConversionPct,
        COALESCE(c.FirstTimeWindowMedallingNOCs, 0) AS FirstTimeWindowMedallingNOCs,
        CAST(100.0 * COALESCE(c.FirstTimeWindowMedallingNOCs, 0) / NULLIF(c.DistinctMedallingNOCs, 0) AS DECIMAL(6,2)) AS FirstTimeMedallistSharePct
    FROM Participating p
    LEFT JOIN GamesConcentration c ON p.GamesKey = c.GamesKey
    ORDER BY p.GamesYear;
END;
GO

/* 5. Top NOCs breakdown per Games (for Concentration drill-down) */
CREATE OR ALTER PROCEDURE rpt.usp_TopNOCHierarchy
    @Season     VARCHAR(10) = 'Summer',
    @GamesYear  INT         = 2016,
    @MedalScope VARCHAR(10) = 'ALL',
    @TopN       INT         = 10
AS
BEGIN
    SET NOCOUNT ON;

    ;WITH NocCounts AS (
        SELECT
            m.GamesYear,
            m.GamesName,
            m.NOCCode,
            m.RegionName,
            SUM(CASE WHEN m.MedalType = 'Gold'   THEN 1 ELSE 0 END) AS GoldMedals,
            SUM(CASE WHEN m.MedalType = 'Silver' THEN 1 ELSE 0 END) AS SilverMedals,
            SUM(CASE WHEN m.MedalType = 'Bronze' THEN 1 ELSE 0 END) AS BronzeMedals,
            COUNT(*) AS TotalMedals
        FROM dw.vw_TeamDeduplicatedMedals m
        WHERE m.Season    = @Season
          AND m.GamesYear = @GamesYear
          AND (@MedalScope = 'ALL' OR m.MedalType = 'Gold')
        GROUP BY m.GamesYear, m.GamesName, m.NOCCode, m.RegionName
    ),
    WithShare AS (
        SELECT
            *,
            SUM(TotalMedals) OVER () AS GamesTotalMedals,
            ROW_NUMBER() OVER (ORDER BY TotalMedals DESC, GoldMedals DESC, NOCCode ASC) AS NocRank
        FROM NocCounts
    )
    SELECT TOP (@TopN)
        NocRank,
        GamesYear,
        GamesName,
        NOCCode,
        RegionName,
        GoldMedals,
        SilverMedals,
        BronzeMedals,
        TotalMedals,
        CAST(100.0 * TotalMedals / NULLIF(GamesTotalMedals, 0) AS DECIMAL(6,2)) AS MedalSharePct
    FROM WithShare
    ORDER BY NocRank;
END;
GO

PRINT 'Step 08 complete: Created Task 2 stored procedures in [rpt].';
GO
