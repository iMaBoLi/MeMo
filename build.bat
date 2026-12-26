@echo off
rem Double-click to build MeMo.exe from nothing: tools, Python, libraries, tests, program.
rem Needs only Windows 10 or 11 and an internet connection.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0server"

echo [1/4] Tools
where uv >nul 2>nul
if errorlevel 1 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)
where uv >nul 2>nul
if errorlevel 1 goto :failed

rem A running MeMo locks the files that are about to be replaced (this folder only).
powershell -NoProfile -Command "Get-Process MeMo,memo,python,pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path (Get-Location) '.venv\*') -or $_.Path -eq (Join-Path (Get-Location) 'dist\MeMo\MeMo.exe') } | ForEach-Object { taskkill /F /T /PID $_.Id }"

echo [2/4] Python and libraries
uv python install 3.12
if errorlevel 1 goto :failed
uv sync --python 3.12
if errorlevel 1 goto :failed

echo [3/4] Tests
uv run pytest -q
if errorlevel 1 goto :failed

echo [4/4] Building and checking MeMo (several minutes)
uv run --with pyinstaller python build_exe.py
if errorlevel 1 goto :failed

echo.
echo Done: %CD%\dist\MeMo\MeMo.exe
explorer /select,"%CD%\dist\MeMo\MeMo.exe"
pause
exit /b 0

:failed
echo.
echo The build failed. The reason is above.
pause
exit /b 1
