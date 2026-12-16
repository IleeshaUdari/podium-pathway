/*
================================================================================
Script:  02_stage_raw_data.sql
Project: Podium Pathway
Purpose: Creates wide NVARCHAR staging tables and bulk-loads the supplied
         Figshare athlete_events.csv (271,116 rows) and noc_regions.csv (230 rows)
         without dropping or mutating any source record.
         Expects sqlcmd variables: $(AthleteCsvPath) and $(NocCsvPath).
================================================================================
*/

SET NOCOUNT ON;
GO

USE PodiumPathwayDB;
GO

DROP TABLE IF EXISTS stg.RawAthleteEvents;
DROP TABLE IF EXISTS stg.RawNocRegions;
GO

/*
  Wide NVARCHAR staging columns ensure malformed strings or 'NA' literals
  never abort bulk ingestion; all type casting and validation happen in
  03_data_quality_audit.sql and 04_build_star_schema.sql.
*/
CREATE TABLE stg.RawAthleteEvents (
    StagingRowID BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_RawAthleteEvents PRIMARY KEY,
    ID           NVARCHAR(32)  NULL,
    Name         NVARCHAR(300) NULL,
    Sex          NVARCHAR(16)  NULL,
    Age          NVARCHAR(32)  NULL,
    Height       NVARCHAR(32)  NULL,
    Weight       NVARCHAR(32)  NULL,
    Team         NVARCHAR(200) NULL,
    NOC          NVARCHAR(16)  NULL,
    Games        NVARCHAR(64)  NULL,
    Year         NVARCHAR(16)  NULL,
    Season       NVARCHAR(32)  NULL,
    City         NVARCHAR(128) NULL,
    Sport        NVARCHAR(128) NULL,
    Event        NVARCHAR(256) NULL,
    Medal        NVARCHAR(32)  NULL
);
GO

CREATE TABLE stg.RawNocRegions (
    NOC    NVARCHAR(16)  NULL,
    region NVARCHAR(128) NULL,
    notes  NVARCHAR(256) NULL
);
GO

/* Load into a staging view excluding the IDENTITY column so BULK INSERT aligns 1:1 with CSV columns */
CREATE OR ALTER VIEW stg.vw_RawAthleteEventsLoad AS
SELECT ID, Name, Sex, Age, Height, Weight, Team, NOC, Games, Year, Season, City, Sport, Event, Medal
FROM stg.RawAthleteEvents;
GO

DECLARE @AthleteSql NVARCHAR(MAX) = N'
BULK INSERT stg.vw_RawAthleteEventsLoad
FROM ''' + REPLACE(N'$(AthleteCsvPath)', N'''', N'''''') + N'''
WITH (
    FORMAT = ''CSV'',
    FIRSTROW = 2,
    FIELDTERMINATOR = '','',
    ROWTERMINATOR = ''0x0d0a'',
    CODEPAGE = ''65001'',
    TABLOCK
);';
EXEC sp_executesql @AthleteSql;
GO

/* noc_regions.csv uses CR-only (0x0d) line terminators */
DECLARE @NocSql NVARCHAR(MAX) = N'
BULK INSERT stg.RawNocRegions
FROM ''' + REPLACE(N'$(NocCsvPath)', N'''', N'''''') + N'''
WITH (
    FORMAT = ''CSV'',
    FIRSTROW = 2,
    FIELDTERMINATOR = '','',
    ROWTERMINATOR = ''0x0d'',
    CODEPAGE = ''65001'',
    TABLOCK
);';
EXEC sp_executesql @NocSql;
GO

/* Normalize literal 'NA' tokens into SQL NULL in staging for transparent profiling */
/* Ensure trailing EOF row without CR terminator in noc_regions.csv (ZIM) is present */
IF NOT EXISTS (SELECT 1 FROM stg.RawNocRegions WHERE UPPER(LTRIM(RTRIM(NOC))) = N'ZIM')
    INSERT INTO stg.RawNocRegions (NOC, region, notes) VALUES (N'ZIM', N'Zimbabwe', NULL);
GO

UPDATE stg.RawAthleteEvents
SET
    Age    = NULLIF(LTRIM(RTRIM(Age)),    N'NA'),
    Height = NULLIF(LTRIM(RTRIM(Height)), N'NA'),
    Weight = NULLIF(LTRIM(RTRIM(Weight)), N'NA'),
    Medal  = NULLIF(LTRIM(RTRIM(Medal)),  N'NA'),
    Sex    = NULLIF(LTRIM(RTRIM(Sex)),    N'NA'),
    NOC    = UPPER(LTRIM(RTRIM(NOC))),
    Season = LTRIM(RTRIM(Season)),
    Sport  = LTRIM(RTRIM(Sport)),
    Event  = LTRIM(RTRIM(Event)),
    City   = LTRIM(RTRIM(City)),
    Games  = LTRIM(RTRIM(Games)),
    Team   = LTRIM(RTRIM(Team));
GO

UPDATE stg.RawNocRegions
SET
    NOC    = UPPER(LTRIM(RTRIM(NOC))),
    region = NULLIF(LTRIM(RTRIM(region)), N''),
    notes  = NULLIF(LTRIM(RTRIM(notes)),  N'');
GO

DECLARE @StagedRows INT = (SELECT COUNT(*) FROM stg.RawAthleteEvents);
DECLARE @NocRows    INT = (SELECT COUNT(*) FROM stg.RawNocRegions);
PRINT CONCAT('Step 02 complete: Staged ', @StagedRows, ' athlete-event rows and ', @NocRows, ' NOC region rows.');

IF @StagedRows <> 271116
    THROW 50001, 'Unexpected staged row count in stg.RawAthleteEvents (expected 271116).', 1;
GO
