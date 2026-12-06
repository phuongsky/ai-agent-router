[CmdletBinding()]
param(
    [Parameter(Position = 0)][ValidateSet('detect', 'generate', 'apply', 'rollback', 'status')][string]$Action = 'detect',
    [string]$Workspace,
    [string]$Output,
    [ValidateSet('antigravity', 'claude-code', 'codex')][string[]]$Agent,
    [switch]$Confirm,
    [switch]$DryRun,
    [switch]$Uvx,
    [string]$ServerName
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$SrcDir = Join-Path $Root 'src'

if (Test-Path $VenvPython) {
    $PythonCmd = $VenvPython
    $PrefixArgs = @()
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $PythonCmd = 'py'
    $PrefixArgs = @('-3')
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $PythonCmd = 'python'
    $PrefixArgs = @()
} else {
    throw 'Python 3.11+ or .venv\Scripts\python.exe is required.'
}

$PrevPyPath = $env:PYTHONPATH
if ([string]::IsNullOrWhiteSpace($PrevPyPath)) {
    $env:PYTHONPATH = $SrcDir
} else {
    $env:PYTHONPATH = "$SrcDir$([System.IO.Path]::PathSeparator)$PrevPyPath"
}

try {
    $ArgsList = @()
    $ArgsList += $PrefixArgs
    $ArgsList += @('-m', 'requirement_router.agent_adapters', $Action)
    if ($Workspace) { $ArgsList += @('--workspace', $Workspace) }
    if ($Output) { $ArgsList += @('--output', $Output) }
    if ($Agent) { foreach ($a in $Agent) { $ArgsList += @('--agent', $a) } }
    if ($Confirm) { $ArgsList += '--confirm' }
    if ($DryRun) { $ArgsList += '--dry-run' }
    if ($Uvx) { $ArgsList += '--uvx' }
    if ($ServerName) { $ArgsList += @('--server-name', $ServerName) }
    & $PythonCmd @ArgsList
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    $env:PYTHONPATH = $PrevPyPath
}
