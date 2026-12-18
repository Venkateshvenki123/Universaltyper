$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onefile --name UniversalAutoTyper app.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
