/*
================================================================================
Script:  06_task1_benchmark_views.sql
Project: Podium Pathway
Purpose: Task 1 Benchmark Views using PERCENTILE_CONT (0.25, 0.50, 0.75) per
         Sport and Sex on deduplicated athlete-sport-Games profiles:
           1) dw.vw_BenchmarkMedallistVsNonMedallist
           2) dw.vw_BenchmarkAllParticipants
           3) dw.vw_DataCompletenessBySportDecade
           4) dw.vw_SportPhysicalSeparationSummary
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

/*
  View 1: Medallist vs Non-medallist percentiles (P25, Median, P75) per Sport and Sex.
  Uses SQL Server PERCENTILE_CONT window functions over distinct (Sport, Sex, CohortGroup).
*/
CREATE OR ALTER VIEW dw.vw_BenchmarkMedallistVsNonMedallist
AS
WITH Quantiles AS (
    SELECT
        Sport,
        Sex,
        CohortGroup,
        COUNT(*) OVER (PARTITION BY Sport, Sex, CohortGroup) AS SampleSize,
        SUM(CASE WHEN Age IS NOT NULL THEN 1 ELSE 0 END) OVER (PARTITION BY Sport, Sex, CohortGroup) AS AgeSampleSize,
        SUM(CASE WHEN HeightCm IS NOT NULL THEN 1 ELSE 0 END) OVER (PARTITION BY Sport, Sex, CohortGroup) AS HeightSampleSize,
        SUM(CASE WHEN WeightKg IS NOT NULL THEN 1 ELSE 0 END) OVER (PARTITION BY Sport, Sex, CohortGroup) AS WeightSampleSize,
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER (PARTITION BY Sport, Sex, CohortGroup) AS AgeP25,
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER (PARTITION BY Sport, Sex, CohortGroup) AS AgeMedian,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER (PARTITION BY Sport, Sex, CohortGroup) AS AgeP75,
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER (PARTITION BY Sport, Sex, CohortGroup) AS HeightP25,
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER (PARTITION BY Sport, Sex, CohortGroup) AS HeightMedian,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER (PARTITION BY Sport, Sex, CohortGroup) AS HeightP75,
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER (PARTITION BY Sport, Sex, CohortGroup) AS WeightP25,
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER (PARTITION BY Sport, Sex, CohortGroup) AS WeightMedian,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER (PARTITION BY Sport, Sex, CohortGroup) AS WeightP75
    FROM dw.vw_AthleteSportProfileDeduplicated
)
SELECT DISTINCT
    Sport,
    Sex,
    CohortGroup,
    SampleSize,
    AgeSampleSize,
    HeightSampleSize,
    WeightSampleSize,
    CAST(100.0 * AgeSampleSize    / NULLIF(SampleSize, 0) AS DECIMAL(5,2)) AS AgeCompletenessPct,
    CAST(100.0 * HeightSampleSize / NULLIF(SampleSize, 0) AS DECIMAL(5,2)) AS HeightCompletenessPct,
    CAST(100.0 * WeightSampleSize / NULLIF(SampleSize, 0) AS DECIMAL(5,2)) AS WeightCompletenessPct,
    CAST(AgeP25       AS DECIMAL(6,2)) AS AgeP25,
    CAST(AgeMedian    AS DECIMAL(6,2)) AS AgeMedian,
    CAST(AgeP75       AS DECIMAL(6,2)) AS AgeP75,
    CAST(HeightP25    AS DECIMAL(6,2)) AS HeightP25,
    CAST(HeightMedian AS DECIMAL(6,2)) AS HeightMedian,
    CAST(HeightP75    AS DECIMAL(6,2)) AS HeightP75,
    CAST(WeightP25    AS DECIMAL(6,2)) AS WeightP25,
    CAST(WeightMedian AS DECIMAL(6,2)) AS WeightMedian,
    CAST(WeightP75    AS DECIMAL(6,2)) AS WeightP75
FROM Quantiles;
GO

/*
  View 2: All Participants distribution quantiles per Sport and Sex.
*/
CREATE OR ALTER VIEW dw.vw_BenchmarkAllParticipants
AS
WITH Quantiles AS (
    SELECT
        Sport,
        Sex,
        COUNT(*) OVER (PARTITION BY Sport, Sex) AS SampleSize,
        SUM(CASE WHEN Age IS NOT NULL THEN 1 ELSE 0 END) OVER (PARTITION BY Sport, Sex) AS AgeSampleSize,
        SUM(CASE WHEN HeightCm IS NOT NULL THEN 1 ELSE 0 END) OVER (PARTITION BY Sport, Sex) AS HeightSampleSize,
        SUM(CASE WHEN WeightKg IS NOT NULL THEN 1 ELSE 0 END) OVER (PARTITION BY Sport, Sex) AS WeightSampleSize,
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER (PARTITION BY Sport, Sex) AS AgeP25,
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER (PARTITION BY Sport, Sex) AS AgeMedian,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER (PARTITION BY Sport, Sex) AS AgeP75,
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER (PARTITION BY Sport, Sex) AS HeightP25,
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER (PARTITION BY Sport, Sex) AS HeightMedian,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER (PARTITION BY Sport, Sex) AS HeightP75,
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER (PARTITION BY Sport, Sex) AS WeightP25,
        PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER (PARTITION BY Sport, Sex) AS WeightMedian,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER (PARTITION BY Sport, Sex) AS WeightP75
    FROM dw.vw_AthleteSportProfileDeduplicated
)
SELECT DISTINCT
    Sport,
    Sex,
    SampleSize,
    AgeSampleSize,
    HeightSampleSize,
    WeightSampleSize,
    CAST(100.0 * AgeSampleSize    / NULLIF(SampleSize, 0) AS DECIMAL(5,2)) AS AgeCompletenessPct,
    CAST(100.0 * HeightSampleSize / NULLIF(SampleSize, 0) AS DECIMAL(5,2)) AS HeightCompletenessPct,
    CAST(100.0 * WeightSampleSize / NULLIF(SampleSize, 0) AS DECIMAL(5,2)) AS WeightCompletenessPct,
    CAST(AgeP25       AS DECIMAL(6,2)) AS AgeP25,
    CAST(AgeMedian    AS DECIMAL(6,2)) AS AgeMedian,
    CAST(AgeP75       AS DECIMAL(6,2)) AS AgeP75,
    CAST(HeightP25    AS DECIMAL(6,2)) AS HeightP25,
    CAST(HeightMedian AS DECIMAL(6,2)) AS HeightMedian,
    CAST(HeightP75    AS DECIMAL(6,2)) AS HeightP75,
    CAST(WeightP25    AS DECIMAL(6,2)) AS WeightP25,
    CAST(WeightMedian AS DECIMAL(6,2)) AS WeightMedian,
    CAST(WeightP75    AS DECIMAL(6,2)) AS WeightP75
FROM Quantiles;
GO

/*
  View 3: Data Completeness / Missingness by Sport and Decade (surfacing both
  historical staging context and 1996-2016 analysis scope).
*/
CREATE OR ALTER VIEW dw.vw_DataCompletenessBySportDecade
AS
SELECT
    Sport,
    DecadeLabel,
    DecadeStartYear,
    InAnalysisScope,
    TotalRows,
    MissingAgeCnt,
    MissingAgePct,
    MissingHeightCnt,
    MissingHeightPct,
    MissingWeightCnt,
    MissingWeightPct,
    CAST(100.0 - MissingHeightPct AS DECIMAL(6,2)) AS HeightCompletenessPct,
    CAST(100.0 - MissingWeightPct AS DECIMAL(6,2)) AS WeightCompletenessPct
FROM dq.MissingnessBySportDecade;
GO

/*
  View 4: Sport Physical Separation Summary (Medallist minus Non-medallist medians).
*/
CREATE OR ALTER VIEW dw.vw_SportPhysicalSeparationSummary
AS
SELECT
    m.Sport,
    m.Sex,
    m.SampleSize AS MedallistN,
    nm.SampleSize AS NonMedallistN,
    m.HeightCompletenessPct AS MedallistHeightCompletenessPct,
    m.WeightCompletenessPct AS MedallistWeightCompletenessPct,
    m.AgeMedian    AS MedallistAgeMedian,
    nm.AgeMedian   AS NonMedallistAgeMedian,
    CAST(m.AgeMedian - nm.AgeMedian AS DECIMAL(6,2))       AS AgeMedianDelta,
    m.HeightMedian AS MedallistHeightMedian,
    nm.HeightMedian AS NonMedallistHeightMedian,
    CAST(m.HeightMedian - nm.HeightMedian AS DECIMAL(6,2)) AS HeightMedianDeltaCm,
    m.WeightMedian AS MedallistWeightMedian,
    nm.WeightMedian AS NonMedallistWeightMedian,
    CAST(m.WeightMedian - nm.WeightMedian AS DECIMAL(6,2)) AS WeightMedianDeltaKg
FROM dw.vw_BenchmarkMedallistVsNonMedallist m
INNER JOIN dw.vw_BenchmarkMedallistVsNonMedallist nm
    ON m.Sport = nm.Sport
   AND m.Sex   = nm.Sex
   AND m.CohortGroup = 'Medallist'
   AND nm.CohortGroup = 'Non-medallist';
GO

PRINT 'Step 06 complete: Created 4 Task 1 benchmark views using PERCENTILE_CONT.';
GO
