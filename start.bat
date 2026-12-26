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
uv run --no-dev memo start
pause
