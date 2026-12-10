[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
$Python=Join-Path $Root '.venv\Scripts\python.exe'
Write-Host 'UTO v1.2 adapter upgrade' -ForegroundColor Cyan
if (-not (Test-Path $Python)) { throw 'UTO v1.1 virtual environment not found. Run install-v11.ps1 -Apply first.' }
if (-not $Apply) { Write-Host 'DRY RUN: will update editable package from this source folder.' -ForegroundColor Yellow; exit 0 }
& $Python -m pip install -e $Root
if ($LASTEXITCODE -ne 0) { throw 'Package upgrade failed.' }
Write-Host 'UTO v1.2 installed. No IDE config was changed.' -ForegroundColor Green
