$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
