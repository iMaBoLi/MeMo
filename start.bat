@echo off
rem Double-click to set up and run MeMo on Windows.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0server"
where uv >nul 2>nul
if errorlevel 1 (
    echo Installing uv...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)
rem A MeMo that is still running locks its files, so close it first (this folder only).
powershell -NoProfile -Command "Get-Process memo -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path (Get-Location) '.venv\*') } | ForEach-Object { taskkill /F /T /PID $_.Id }"
uv run --no-dev memo start
pause
