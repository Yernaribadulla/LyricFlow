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
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm LyricFlow.spec
if ($LASTEXITCODE) { throw 'Packaging failed' }
Copy-Item -LiteralPath 'extension' -Destination 'dist\LyricFlow\extension' -Recurse -Force
Copy-Item -LiteralPath 'README.md' -Destination 'dist\LyricFlow\README.md' -Force
Copy-Item -LiteralPath 'docs' -Destination 'dist\LyricFlow\docs' -Recurse -Force
& .\.venv\Scripts\python.exe scripts\release.py
if ($LASTEXITCODE) { throw 'Release packaging failed' }
Write-Host 'Build ready: dist\LyricFlow\LyricFlow.exe'
