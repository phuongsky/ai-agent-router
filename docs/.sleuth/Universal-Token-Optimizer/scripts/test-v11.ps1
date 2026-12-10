$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
$VenvPython=Join-Path $Root '.venv\Scripts\python.exe'
$Python=if (Test-Path $VenvPython) { $VenvPython } else { 'python' }
Push-Location $Root
try {
  & $Python -m unittest discover -s tests -v
  & $Python -m compileall -q .\uto
} finally { Pop-Location }
