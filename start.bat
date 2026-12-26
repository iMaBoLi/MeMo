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
powershell -NoProfile -Command "Get-Process memo,python,pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path (Get-Location) '.venv\*') } | ForEach-Object { taskkill /F /T /PID $_.Id }"
uv sync --no-dev
if errorlevel 1 (
    pause
    exit /b 1
)
rem Run without a console window; closing MeMo's window leaves it next to the clock.
start "" ".venv\Scripts\pythonw.exe" -m memo
