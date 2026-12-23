$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
uv sync --locked --python 3.12
if ($LASTEXITCODE) { throw 'Python setup failed' }
npm.cmd --prefix frontend ci --engine-strict
if ($LASTEXITCODE) { throw 'Node setup failed' }
npm.cmd --prefix frontend run build
if ($LASTEXITCODE) { throw 'Build failed' }
