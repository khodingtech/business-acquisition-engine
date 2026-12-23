$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
.\.venv\Scripts\python.exe -m backend.db
if ($LASTEXITCODE) { throw 'Migration failed' }
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --no-access-log
