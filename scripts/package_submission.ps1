<#
.SYNOPSIS
    Assembles the submission archive matching the assignment folder specification:
      Database/PodiumPathwayDB.bak
      SQL/*.sql
      PowerBI/*
      Reports/*.rdl, Task1_Insight_Memo.pdf, Task2_Interpretation_Note.pdf
      Report.pdf
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$DistDir = Join-Path $RootDir "dist"
$StageDir = Join-Path $DistDir "staging_zip"
$ZipPath = Join-Path $DistDir "PodiumPathway_ADSC40_Assignment1.zip"

if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }

New-Item -ItemType Directory -Force -Path (Join-Path $StageDir "Database") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StageDir "SQL") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StageDir "PowerBI") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StageDir "Reports") | Out-Null

$BakFile = Join-Path $RootDir "database\PodiumPathwayDB.bak"
if (-not (Test-Path $BakFile)) { throw "Missing $BakFile. Run scripts\build_database.ps1 first." }
Copy-Item $BakFile (Join-Path $StageDir "Database\PodiumPathwayDB.bak")

Copy-Item (Join-Path $RootDir "sql\*.sql") (Join-Path $StageDir "SQL")
Copy-Item (Join-Path $RootDir "bi\powerbi\*") (Join-Path $StageDir "PowerBI")
Copy-Item (Join-Path $RootDir "bi\rdl\*.rdl") (Join-Path $StageDir "Reports")
Copy-Item (Join-Path $RootDir "reports\Task1_Insight_Memo.pdf") (Join-Path $StageDir "Reports")
Copy-Item (Join-Path $RootDir "reports\Task2_Interpretation_Note.pdf") (Join-Path $StageDir "Reports")
Copy-Item (Join-Path $RootDir "reports\Report.pdf") (Join-Path $StageDir "Report.pdf")

Compress-Archive -Path (Join-Path $StageDir "*") -DestinationPath $ZipPath -Force
Remove-Item -Recurse -Force $StageDir

$SizeMB = [Math]::Round((Get-Item $ZipPath).Length / 1MB, 2)
Write-Host "Submission ZIP created: $ZipPath ($SizeMB MB)" -ForegroundColor Green
