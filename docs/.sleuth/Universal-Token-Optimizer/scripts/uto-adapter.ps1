[CmdletBinding()]
param(
    [Parameter(Position=0)][ValidateSet('detect','generate','apply','status')][string]$Action = 'detect',
    [string]$Workspace,
    [string]$Output,
    [ValidateSet('antigravity','claude-code','codex')][string[]]$Agent,
    [switch]$Confirm
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw "UTO venv not found: $Python. Run .\scripts\install-v11.ps1 -Apply first." }
$ArgsList = @('-m','uto.adapters.cli',$Action)
if ($Workspace) { $ArgsList += @('--workspace',$Workspace) }
if ($Output) { $ArgsList += @('--output',$Output) }
if ($Agent) { foreach ($a in $Agent) { $ArgsList += @('--agent',$a) } }
if ($Confirm) { $ArgsList += '--confirm' }
& $Python @ArgsList
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
