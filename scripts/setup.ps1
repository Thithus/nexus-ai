$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = Get-Command py -ErrorAction SilentlyContinue
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    if ($python) { & py -3 -m venv .venv } else { & python -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw "Python venv creation failed. Install Python 3.11 or 3.12 first." }
}
$exe = Join-Path $PWD ".venv\Scripts\python.exe"
& $exe -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11+ required'"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ required." }
& $exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed. Check internet access and Python version." }
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Write-Host "NEXUS installed. Run START.cmd."
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "Optional: install Ollama from https://ollama.com/download/windows, then run ollama pull qwen2.5:1.5b"
} else {
    Write-Host "Optional: run ollama pull qwen2.5:1.5b if the model is not installed."
}
