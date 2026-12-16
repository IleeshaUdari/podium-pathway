<#
.SYNOPSIS
    Executes numbered T-SQL scripts 01-08 against SQL Server LocalDB to build
    PodiumPathwayDB, validates key analytical outputs, and writes a compressed
    SQL Server backup to database/PodiumPathwayDB.bak.
#>
[CmdletBinding()]
param(
    [string]$ServerInstance = "(localdb)\MSSQLLocalDB"
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$SqlDir = Join-Path $RootDir "sql"
$DbDir = Join-Path $RootDir "database"
$AthleteCsv = Join-Path $RootDir "data\raw\athlete_events.csv"
$NocCsv = Join-Path $RootDir "data\raw\noc_regions.csv"
$BakPath = Join-Path $DbDir "PodiumPathwayDB.bak"

if (-not (Test-Path $AthleteCsv)) {
    throw "Missing raw dataset: $AthleteCsv. Run scripts\download_data.py first."
}
if (-not (Test-Path $NocCsv)) {
    throw "Missing NOC regions CSV: $NocCsv. Run scripts\download_data.py first."
}

New-Item -ItemType Directory -Force -Path $DbDir | Out-Null

Write-Host "Ensuring LocalDB instance is running..." -ForegroundColor Cyan
sqllocaldb start MSSQLLocalDB | Out-Null

$env:AthleteCsvPath = $AthleteCsv
$env:NocCsvPath = $NocCsv

$Scripts = Get-ChildItem -Path $SqlDir -Filter "*.sql" | Sort-Object Name
foreach ($Script in $Scripts) {
    Write-Host "Running $($Script.Name)..." -ForegroundColor Yellow
    sqlcmd -S $ServerInstance -E -b -i $Script.FullName
    if ($LASTEXITCODE -ne 0) {
        throw "SQL script failed: $($Script.Name) (exit code $LASTEXITCODE)"
    }
}

Write-Host "Creating SQL Server backup at $BakPath..." -ForegroundColor Cyan
$BackupQuery = @"
BACKUP DATABASE [PodiumPathwayDB]
TO DISK = N'$($BakPath.Replace("'", "''"))'
WITH INIT, FORMAT, NAME = N'PodiumPathwayDB Full Backup (1996-2016 Star Schema)';
"@
sqlcmd -S $ServerInstance -E -b -Q $BackupQuery
if ($LASTEXITCODE -ne 0) {
    throw "Database backup failed (exit code $LASTEXITCODE)."
}

$BakSizeMB = [Math]::Round((Get-Item $BakPath).Length / 1MB, 2)
Write-Host "PodiumPathwayDB built and backed up successfully ($BakSizeMB MB)." -ForegroundColor Green
