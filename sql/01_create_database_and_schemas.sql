/*
================================================================================
Script:  01_create_database_and_schemas.sql
Project: Podium Pathway — Athlete Profile Benchmarking & Parity Audit
Purpose: Creates PodiumPathwayDB (idempotently) and isolates warehouse layers
         into dedicated schemas:
           - stg : Raw landing zone (100% of Figshare CSV rows, zero loss)
           - dq  : Data quality audit logs, column profiles, missingness stats
           - dw  : Analytical star schema (Atlanta 1996 - Rio 2016, PII-free)
           - rpt : Parameterised reporting views & stored procedures
Run:     sqlcmd -S "(localdb)\MSSQLLocalDB" -E -i sql\01_create_database_and_schemas.sql
================================================================================
*/

SET NOCOUNT ON;
GO

USE master;
GO

IF DB_ID(N'PodiumPathwayDB') IS NULL
BEGIN
    CREATE DATABASE PodiumPathwayDB;
    PRINT 'Created database PodiumPathwayDB.';
END
ELSE
BEGIN
    PRINT 'Database PodiumPathwayDB already exists; ensuring schemas exist.';
END
GO

USE PodiumPathwayDB;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'stg')
    EXEC(N'CREATE SCHEMA stg AUTHORIZATION dbo;');
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'dq')
    EXEC(N'CREATE SCHEMA dq AUTHORIZATION dbo;');
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'dw')
    EXEC(N'CREATE SCHEMA dw AUTHORIZATION dbo;');
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'rpt')
    EXEC(N'CREATE SCHEMA rpt AUTHORIZATION dbo;');
GO

PRINT 'Step 01 complete: PodiumPathwayDB and schemas (stg, dq, dw, rpt) verified.';
GO
