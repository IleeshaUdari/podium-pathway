/*
================================================================================
Script:  07_task1_functions_and_proc.sql
Project: Podium Pathway
Purpose: Implements Task 1 programmability layer:
           1) Scalar function dw.fn_SampleReliabilityTier(@SampleSize)
              Reliability threshold justification: N >= 30 provides stable
              empirical P25/P50/P75 quantile estimates under standard order-
              statistic confidence intervals; 15 <= N < 30 triggers Caution;
              N < 15 triggers Insufficient Sample warning.
           2) Inline TVF dw.fn_ComputeProfilePercentiles(...)
              Computes exact empirical percentile rank of a supplied
              (@Age, @HeightCm, @WeightKg) profile against Medallists and All
              Participants within a Sport, Sex, and Year window.
           3) Stored procedure dbo.usp_ProfileBenchmark (with dw wrapper)
              Exact required signature:
              (@Sport, @Sex, @FromYear, @ToYear, @Age, @HeightCm, @WeightKg)
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

CREATE OR ALTER FUNCTION dw.fn_SampleReliabilityTier (@SampleSize INT)
RETURNS VARCHAR(32)
WITH SCHEMABINDING
AS
BEGIN
    RETURN CASE
        WHEN @SampleSize IS NULL OR @SampleSize = 0 THEN 'No Data (N=0)'
        WHEN @SampleSize < 15 THEN 'Insufficient (N<15)'
        WHEN @SampleSize < 30 THEN 'Caution (15<=N<30)'
        ELSE 'Reliable (N>=30)'
    END;
END;
GO

CREATE OR ALTER FUNCTION dw.fn_ComputeProfilePercentiles (
    @Sport    NVARCHAR(100),
    @Sex      CHAR(1),
    @FromYear INT,
    @ToYear   INT,
    @Age      DECIMAL(5,1),
    @HeightCm DECIMAL(5,1),
    @WeightKg DECIMAL(5,1)
)
RETURNS TABLE
AS
RETURN
(
    WITH Cohort AS (
        SELECT
            Age,
            HeightCm,
            WeightKg,
            IsMedallist
        FROM dw.vw_AthleteSportProfileDeduplicated
        WHERE Sport = @Sport
          AND Sex   = @Sex
          AND GamesYear BETWEEN @FromYear AND @ToYear
    ),
    Aggregated AS (
        SELECT
            COUNT(*) AS AllParticipantN,
            SUM(CASE WHEN IsMedallist = 1 THEN 1 ELSE 0 END) AS MedallistN,
            SUM(CASE WHEN Age      IS NOT NULL THEN 1 ELSE 0 END) AS AllAgeN,
            SUM(CASE WHEN HeightCm IS NOT NULL THEN 1 ELSE 0 END) AS AllHeightN,
            SUM(CASE WHEN WeightKg IS NOT NULL THEN 1 ELSE 0 END) AS AllWeightN,
            SUM(CASE WHEN IsMedallist = 1 AND Age      IS NOT NULL THEN 1 ELSE 0 END) AS MedAgeN,
            SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL THEN 1 ELSE 0 END) AS MedHeightN,
            SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL THEN 1 ELSE 0 END) AS MedWeightN,

            /* Mid-rank empirical percentile: (count < x + 0.5 * count == x) / N * 100 */
            CAST(100.0 * (
                SUM(CASE WHEN Age IS NOT NULL AND Age < @Age THEN 1.0 ELSE 0.0 END) +
                0.5 * SUM(CASE WHEN Age IS NOT NULL AND Age = @Age THEN 1.0 ELSE 0.0 END)
            ) / NULLIF(SUM(CASE WHEN Age IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS AgePctAll,

            CAST(100.0 * (
                SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL AND Age < @Age THEN 1.0 ELSE 0.0 END) +
                0.5 * SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL AND Age = @Age THEN 1.0 ELSE 0.0 END)
            ) / NULLIF(SUM(CASE WHEN IsMedallist = 1 AND Age IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS AgePctMedallist,

            CAST(100.0 * (
                SUM(CASE WHEN HeightCm IS NOT NULL AND HeightCm < @HeightCm THEN 1.0 ELSE 0.0 END) +
                0.5 * SUM(CASE WHEN HeightCm IS NOT NULL AND HeightCm = @HeightCm THEN 1.0 ELSE 0.0 END)
            ) / NULLIF(SUM(CASE WHEN HeightCm IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS HeightPctAll,

            CAST(100.0 * (
                SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL AND HeightCm < @HeightCm THEN 1.0 ELSE 0.0 END) +
                0.5 * SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL AND HeightCm = @HeightCm THEN 1.0 ELSE 0.0 END)
            ) / NULLIF(SUM(CASE WHEN IsMedallist = 1 AND HeightCm IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS HeightPctMedallist,

            CAST(100.0 * (
                SUM(CASE WHEN WeightKg IS NOT NULL AND WeightKg < @WeightKg THEN 1.0 ELSE 0.0 END) +
                0.5 * SUM(CASE WHEN WeightKg IS NOT NULL AND WeightKg = @WeightKg THEN 1.0 ELSE 0.0 END)
            ) / NULLIF(SUM(CASE WHEN WeightKg IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS WeightPctAll,

            CAST(100.0 * (
                SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL AND WeightKg < @WeightKg THEN 1.0 ELSE 0.0 END) +
                0.5 * SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL AND WeightKg = @WeightKg THEN 1.0 ELSE 0.0 END)
            ) / NULLIF(SUM(CASE WHEN IsMedallist = 1 AND WeightKg IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS WeightPctMedallist
        FROM Cohort
    )
    SELECT
        AllParticipantN,
        MedallistN,
        AllAgeN,
        AllHeightN,
        AllWeightN,
        MedAgeN,
        MedHeightN,
        MedWeightN,
        CAST(100.0 * AllHeightN / NULLIF(AllParticipantN, 0) AS DECIMAL(5,2)) AS AllHeightCompletenessPct,
        CAST(100.0 * AllWeightN / NULLIF(AllParticipantN, 0) AS DECIMAL(5,2)) AS AllWeightCompletenessPct,
        CAST(100.0 * MedHeightN / NULLIF(MedallistN, 0)      AS DECIMAL(5,2)) AS MedHeightCompletenessPct,
        CAST(100.0 * MedWeightN / NULLIF(MedallistN, 0)      AS DECIMAL(5,2)) AS MedWeightCompletenessPct,
        AgePctAll,
        AgePctMedallist,
        HeightPctAll,
        HeightPctMedallist,
        WeightPctAll,
        WeightPctMedallist
    FROM Aggregated
);
GO

CREATE OR ALTER PROCEDURE dbo.usp_ProfileBenchmark
    @Sport    NVARCHAR(100),
    @Sex      CHAR(1),
    @FromYear INT = 1996,
    @ToYear   INT = 2016,
    @Age      DECIMAL(5,1),
    @HeightCm DECIMAL(5,1),
    @WeightKg DECIMAL(5,1)
AS
BEGIN
    SET NOCOUNT ON;

    IF @Sex NOT IN ('M', 'F')
        THROW 50010, 'Parameter @Sex must be ''M'' or ''F''.', 1;

    IF @FromYear > @ToYear
        THROW 50011, 'Parameter @FromYear cannot exceed @ToYear.', 1;

    ;WITH Windowed AS (
        SELECT Age, HeightCm, WeightKg, IsMedallist
        FROM dw.vw_AthleteSportProfileDeduplicated
        WHERE Sport = @Sport
          AND Sex   = @Sex
          AND GamesYear BETWEEN @FromYear AND @ToYear
    ),
    MedQuantiles AS (
        SELECT DISTINCT
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER () AS MedAgeP25,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER () AS MedAgeMedian,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER () AS MedAgeP75,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER () AS MedHeightP25,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER () AS MedHeightMedian,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER () AS MedHeightP75,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER () AS MedWeightP25,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER () AS MedWeightMedian,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER () AS MedWeightP75
        FROM Windowed
        WHERE IsMedallist = 1
    ),
    AllQuantiles AS (
        SELECT DISTINCT
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER () AS AllAgeP25,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER () AS AllAgeMedian,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(Age AS FLOAT))      OVER () AS AllAgeP75,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER () AS AllHeightP25,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER () AS AllHeightMedian,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(HeightCm AS FLOAT)) OVER () AS AllHeightP75,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER () AS AllWeightP25,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER () AS AllWeightMedian,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY CAST(WeightKg AS FLOAT)) OVER () AS AllWeightP75
        FROM Windowed
    )
    SELECT
        @Sport    AS Sport,
        @Sex      AS Sex,
        @FromYear AS FromYear,
        @ToYear   AS ToYear,
        @Age      AS InputAge,
        @HeightCm AS InputHeightCm,
        @WeightKg AS InputWeightKg,
        p.AllParticipantN,
        p.MedallistN,
        p.AllAgeN,
        p.AllHeightN,
        p.AllWeightN,
        p.MedAgeN,
        p.MedHeightN,
        p.MedWeightN,
        p.AllHeightCompletenessPct,
        p.AllWeightCompletenessPct,
        p.MedHeightCompletenessPct,
        p.MedWeightCompletenessPct,
        p.AgePctAll,
        p.AgePctMedallist,
        p.HeightPctAll,
        p.HeightPctMedallist,
        p.WeightPctAll,
        p.WeightPctMedallist,
        CAST(mq.MedAgeP25       AS DECIMAL(6,2)) AS MedAgeP25,
        CAST(mq.MedAgeMedian    AS DECIMAL(6,2)) AS MedAgeMedian,
        CAST(mq.MedAgeP75       AS DECIMAL(6,2)) AS MedAgeP75,
        CAST(mq.MedHeightP25    AS DECIMAL(6,2)) AS MedHeightP25,
        CAST(mq.MedHeightMedian AS DECIMAL(6,2)) AS MedHeightMedian,
        CAST(mq.MedHeightP75    AS DECIMAL(6,2)) AS MedHeightP75,
        CAST(mq.MedWeightP25    AS DECIMAL(6,2)) AS MedWeightP25,
        CAST(mq.MedWeightMedian AS DECIMAL(6,2)) AS MedWeightMedian,
        CAST(mq.MedWeightP75    AS DECIMAL(6,2)) AS MedWeightP75,
        CAST(aq.AllAgeP25       AS DECIMAL(6,2)) AS AllAgeP25,
        CAST(aq.AllAgeMedian    AS DECIMAL(6,2)) AS AllAgeMedian,
        CAST(aq.AllAgeP75       AS DECIMAL(6,2)) AS AllAgeP75,
        CAST(aq.AllHeightP25    AS DECIMAL(6,2)) AS AllHeightP25,
        CAST(aq.AllHeightMedian AS DECIMAL(6,2)) AS AllHeightMedian,
        CAST(aq.AllHeightP75    AS DECIMAL(6,2)) AS AllHeightP75,
        CAST(aq.AllWeightP25    AS DECIMAL(6,2)) AS AllWeightP25,
        CAST(aq.AllWeightMedian AS DECIMAL(6,2)) AS AllWeightMedian,
        CAST(aq.AllWeightP75    AS DECIMAL(6,2)) AS AllWeightP75,
        CASE
            WHEN p.MedallistN < 30 OR p.MedHeightN < 30 OR p.MedWeightN < 30
            THEN CAST(1 AS BIT) ELSE CAST(0 AS BIT)
        END AS IsLowSampleSize,
        dw.fn_SampleReliabilityTier(
            CASE
                WHEN p.MedHeightN <= p.MedWeightN AND p.MedHeightN <= p.MedAgeN THEN p.MedHeightN
                WHEN p.MedWeightN <= p.MedHeightN AND p.MedWeightN <= p.MedAgeN THEN p.MedWeightN
                ELSE p.MedAgeN
            END
        ) AS ReliabilityTier
    FROM dw.fn_ComputeProfilePercentiles(@Sport, @Sex, @FromYear, @ToYear, @Age, @HeightCm, @WeightKg) p
    LEFT JOIN MedQuantiles mq ON 1 = 1
    LEFT JOIN AllQuantiles aq ON 1 = 1;
END;
GO

PRINT 'Step 07 complete: Created dw.fn_SampleReliabilityTier, dw.fn_ComputeProfilePercentiles, and dbo.usp_ProfileBenchmark.';
GO
