$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$exe = Join-Path $PWD ".venv\Scripts\python.exe"
if (-not (Test-Path $exe)) { throw "Run SETUP.cmd first." }
& $exe (Join-Path $PWD "run.py") --open
if ($LASTEXITCODE -ne 0) { throw "Startup failed. Check the message above and docs/RECOVERY.md." }
