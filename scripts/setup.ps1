$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    py -3.13 -m venv .venv
    if ($LASTEXITCODE) { throw 'Install Python 3.13 first: py install 3.13' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& .\.venv\Scripts\python.exe -m pip install --no-deps -e .
if ($LASTEXITCODE) { throw 'Project installation failed' }
if (Get-Command npm.cmd -ErrorAction SilentlyContinue) {
    Push-Location frontend
    try { npm.cmd ci; if ($LASTEXITCODE) { throw 'npm ci failed' }; npm.cmd run build; if ($LASTEXITCODE) { throw 'Frontend build failed' } } finally { Pop-Location }
} elseif (-not (Test-Path 'frontend\dist\index.html')) {
    throw 'Install Node.js LTS including npm, then rerun setup.'
}
Write-Host 'Ready. Double-click Start-LyricFlow.cmd'
