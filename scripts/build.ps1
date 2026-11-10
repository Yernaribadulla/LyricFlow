$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Get-Command npm.cmd -ErrorAction SilentlyContinue) {
    Push-Location frontend
    try { npm.cmd ci; if ($LASTEXITCODE) { throw 'npm ci failed' }; npm.cmd run build; if ($LASTEXITCODE) { throw 'UI build failed' } } finally { Pop-Location }
} elseif (Test-Path '.tools\package\bin\npm-cli.js') {
    node .tools\package\bin\npm-cli.js --prefix frontend run build
    if ($LASTEXITCODE) { throw 'UI build failed' }
} else { throw 'Node.js with npm is required for building' }
& .\.venv\Scripts\python.exe -m pytest tests/unit tests/integration
if ($LASTEXITCODE) { throw 'Tests failed' }
$releaseVersion = & .\.venv\Scripts\python.exe -c 'from backend.app.version import VERSION; print(VERSION)'
if ($LASTEXITCODE) { throw 'Cannot determine release version' }
$releaseDist = "dist/v$releaseVersion"
if (Test-Path "$releaseDist/LyricFlow/LyricFlow.exe") { throw 'Release folder already exists; move it aside before rebuilding, after closing the application' }
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath $releaseDist LyricFlow.spec
if ($LASTEXITCODE) { throw 'Packaging failed' }
& .\.venv\Scripts\python.exe scripts\release.py --dist-dir "$releaseDist/LyricFlow" --version $releaseVersion
if ($LASTEXITCODE) { throw 'Release packaging failed' }
Write-Host "Build ready: $releaseDist/LyricFlow/LyricFlow.exe"
