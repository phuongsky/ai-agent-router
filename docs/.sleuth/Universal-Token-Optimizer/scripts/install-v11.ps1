[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
$VenvPython=Join-Path $Root '.venv\Scripts\python.exe'
Write-Host 'UTO v1.2 MCP + Agent Adapter installation plan' -ForegroundColor Cyan
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python 3.10+ is required.' }
python --version
Write-Host "Target virtual environment: $VenvPython" -ForegroundColor Yellow
Write-Host 'No global Python packages or IDE configuration files will be changed.' -ForegroundColor Yellow
if (-not $Apply) { Write-Host 'DRY RUN. Re-run with -Apply after reviewing.' -ForegroundColor Green; exit 0 }
if (-not (Test-Path $VenvPython)) { python -m venv (Join-Path $Root '.venv') }
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e $Root
Write-Host 'UTO v1.2 installed in its isolated virtual environment.' -ForegroundColor Green
Write-Host "MCP command: $VenvPython -m uto.server"
Write-Host 'Run .\scripts\uto-adapter.ps1 detect, then generate. No IDE settings are changed during installation.'
