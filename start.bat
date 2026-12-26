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
rem Ollama runs the command model on this computer.
findstr /i /b "MEMO_AI=gemini" "..\.env" >nul 2>nul
if not errorlevel 1 goto run
where ollama >nul 2>nul
if not errorlevel 1 goto run
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" goto run
echo Installing Ollama...
winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
:run
uv run --no-dev memo start
pause
