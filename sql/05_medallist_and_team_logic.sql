/*
================================================================================
Script:  05_medallist_and_team_logic.sql
Project: Podium Pathway
Purpose: Implements derived medallist classification, team-event medal
         deduplication, and athlete-sport-Games biometric deduplication:
           1) dw.fn_ClassifyMedal(@RawMedal) -> 'Gold'|'Silver'|'Bronze'|'Non-medal'
           2) dw.vw_TeamDeduplicatedMedals: collapses team rosters to 1 NOC
              medal per (GamesKey, EventKey, NOCKey, MedalType) when IsTeamEvent=1,
              while preserving individual event ties (IsTeamEvent=0).
           3) dw.vw_AthleteSportProfileDeduplicated: 1 physical measurement row
              per (AthleteKey, Sport, GamesKey) with max MedalRank achieved in
              that Sport+Games, preventing multi-event athletes from biasing
              sport anthropometric distributions.
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

CREATE OR ALTER FUNCTION dw.fn_ClassifyMedal (@RawMedal NVARCHAR(32))
RETURNS VARCHAR(10)
WITH SCHEMABINDING
AS
BEGIN
    DECLARE @Trimmed NVARCHAR(32) = LTRIM(RTRIM(@RawMedal));
    RETURN CASE
        WHEN @Trimmed = N'Gold'   THEN 'Gold'
        WHEN @Trimmed = N'Silver' THEN 'Silver'
        WHEN @Trimmed = N'Bronze' THEN 'Bronze'
        ELSE 'Non-medal'
    END;
END;
GO

/*
  Team-Event Medal Deduplication Rule:
  - When e.IsTeamEvent = 1, multiple athletes from the same NOC winning the same
    MedalType in the same Event & Games share one team podium finish -> counted
    as exactly 1 NOC medal (MedalWeight = 1).
  - When e.IsTeamEvent = 0, each winning athlete row represents an independent
    individual medal (preserving authentic ties such as 2000 Swimming 50m Free).
*/
CREATE OR ALTER VIEW dw.vw_TeamDeduplicatedMedals
AS
WITH TeamAggregated AS (
    SELECT
        f.GamesKey,
        g.GamesName,
        g.GamesYear,
        g.Season,
        g.SeasonOrdinal,
        f.EventKey,
        e.Sport,
        e.EventName,
        e.IsTeamEvent,
        f.NOCKey,
        n.NOCCode,
        n.RegionName,
        f.MedalType,
        f.MedalRank,
        COUNT(*) AS WinningAthletesCount
    FROM dw.FactResult f
    INNER JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
    INNER JOIN dw.DimEvent e ON f.EventKey = e.EventKey
    INNER JOIN dw.DimNOC   n ON f.NOCKey   = n.NOCKey
    WHERE f.IsMedallist = 1
      AND e.IsTeamEvent = 1
    GROUP BY
        f.GamesKey, g.GamesName, g.GamesYear, g.Season, g.SeasonOrdinal,
        f.EventKey, e.Sport, e.EventName, e.IsTeamEvent,
        f.NOCKey, n.NOCCode, n.RegionName,
        f.MedalType, f.MedalRank
),
IndividualMedals AS (
    SELECT
        f.GamesKey,
        g.GamesName,
        g.GamesYear,
        g.Season,
        g.SeasonOrdinal,
        f.EventKey,
        e.Sport,
        e.EventName,
        e.IsTeamEvent,
        f.NOCKey,
        n.NOCCode,
        n.RegionName,
        f.MedalType,
        f.MedalRank,
        1 AS WinningAthletesCount
    FROM dw.FactResult f
    INNER JOIN dw.DimGames g ON f.GamesKey = g.GamesKey
    INNER JOIN dw.DimEvent e ON f.EventKey = e.EventKey
    INNER JOIN dw.DimNOC   n ON f.NOCKey   = n.NOCKey
    WHERE f.IsMedallist = 1
      AND e.IsTeamEvent = 0
)
SELECT * FROM TeamAggregated
UNION ALL
SELECT * FROM IndividualMedals;
GO

/*
  Physical Benchmarking Deduplication Rule:
  An athlete competing in 6 swimming events at a single Games appears 6 times in
  FactResult. For physical profile benchmarking, we retain 1 record per
  (AthleteKey, Sport, GamesKey), labelled as Medallist if the athlete won at
  least one medal in that Sport+Games. Implausible biometric entries are
  excluded from physical quantile estimation.
*/
CREATE OR ALTER VIEW dw.vw_AthleteSportProfileDeduplicated
AS
SELECT
    f.AthleteKey,
    a.SourceAthleteID,
    a.Sex,
    e.Sport,
    f.GamesKey,
    g.GamesYear,
    g.Season,
    MAX(f.Age)      AS Age,
    MAX(f.HeightCm) AS HeightCm,
    MAX(f.WeightKg) AS WeightKg,
    MAX(f.Bmi)      AS Bmi,
    MAX(CAST(f.IsMedallist AS TINYINT)) AS IsMedallist,
    MAX(f.MedalRank) AS BestMedalRank,
    CASE WHEN MAX(CAST(f.IsMedallist AS TINYINT)) = 1 THEN 'Medallist' ELSE 'Non-medallist' END AS CohortGroup,
    COUNT(*) AS EventsEnteredInSportGames
FROM dw.FactResult f
INNER JOIN dw.DimAthlete a ON f.AthleteKey = a.AthleteKey
INNER JOIN dw.DimEvent   e ON f.EventKey   = e.EventKey
INNER JOIN dw.DimGames   g ON f.GamesKey   = g.GamesKey
WHERE f.IsImplausibleBiometric = 0
GROUP BY
    f.AthleteKey,
    a.SourceAthleteID,
    a.Sex,
    e.Sport,
    f.GamesKey,
    g.GamesYear,
    g.Season;
GO

/* Verification summary output */
SELECT
    (SELECT COUNT(*) FROM dw.FactResult WHERE IsMedallist = 1) AS RawMedallistAthleteRows,
    (SELECT COUNT(*) FROM dw.vw_TeamDeduplicatedMedals) AS DeduplicatedNOCMedals,
    (SELECT COUNT(*) FROM dw.FactResult) AS FactResultRows,
    (SELECT COUNT(*) FROM dw.vw_AthleteSportProfileDeduplicated) AS DeduplicatedAthleteSportGamesRows;
GO
