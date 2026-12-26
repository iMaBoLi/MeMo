@echo off
rem Double-click to build MeMo.exe. It needs only Windows 10 or 11 and an internet connection.
powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0build.ps1"
if errorlevel 1 (
    echo.
    echo The builder could not start. The reason is above.
    pause
)
