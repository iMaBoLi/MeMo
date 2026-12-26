@echo off
rem Double-click to build MeMo.exe from nothing: tools, Python, libraries, tests, program.
rem Needs only Windows 10 or 11 and an internet connection.
rem Keep the PyInstaller options the same as in .github\workflows\release.yml.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0server"

echo [1/5] Tools
where uv >nul 2>nul
if errorlevel 1 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)
where uv >nul 2>nul
if errorlevel 1 goto :failed

rem A running MeMo locks the files that are about to be replaced (this folder only).
powershell -NoProfile -Command "Get-Process MeMo,memo,python,pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path (Get-Location) '.venv\*') -or $_.Path -eq (Join-Path (Get-Location) 'dist\MeMo.exe') } | ForEach-Object { taskkill /F /T /PID $_.Id }"

echo [2/5] Python and libraries
uv python install 3.12
if errorlevel 1 goto :failed
uv sync --python 3.12
if errorlevel 1 goto :failed

echo [3/5] Tests
uv run pytest -q
if errorlevel 1 goto :failed

echo [4/5] Building MeMo.exe (several minutes)
uv run --with pyinstaller pyinstaller --noconfirm --clean --onefile --windowed --name MeMo --add-data "memo/ui;memo/ui" --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --collect-all _sounddevice_data --hidden-import pystray._win32 memo_app.py
if errorlevel 1 goto :failed

echo [5/5] Checking the program
start /wait "" "dist\MeMo.exe" --selftest
if errorlevel 1 (
    type selftest.txt
    goto :failed
)

echo.
echo Done: %CD%\dist\MeMo.exe
explorer /select,"%CD%\dist\MeMo.exe"
pause
exit /b 0

:failed
echo.
echo The build failed. The reason is above.
pause
exit /b 1
