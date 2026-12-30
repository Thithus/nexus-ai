$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$exe = Join-Path $PWD ".venv\Scripts\python.exe"
if (-not (Test-Path $exe)) { throw "NEXUS environment not installed." }
& $exe scripts/stop.py
if ($LASTEXITCODE -ne 0) { throw "Stop was not completed." }
