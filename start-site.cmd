@echo off
setlocal

set "site_delivery_mode="
if /i "%~1"=="--gmail" set "site_delivery_mode=--gmail"
if /i "%~1"=="--connect-telegram" set "site_delivery_mode=--connect-telegram"

for /f "delims=" %%I in ('where.exe node.exe 2^>nul') do (
    if exist "%%~dpI..\..\python\python.exe" (
        "%%~dpI..\..\python\python.exe" -B "%~dp0server.py" --open-form %site_delivery_mode%
        goto finished
    )
)

py -3 --version >nul 2>nul
if not errorlevel 1 (
    py -3 -B "%~dp0server.py" --open-form %site_delivery_mode%
    goto finished
)

for /f "delims=" %%I in ('powershell.exe -NoProfile -Command "(Get-AppxPackage -Name OpenAI.CodexPrimaryRuntime* -ErrorAction SilentlyContinue).InstallLocation"') do (
    if exist "%%I\dependencies\python\python.exe" (
        "%%I\dependencies\python\python.exe" -B "%~dp0server.py" --open-form %site_delivery_mode%
        goto finished
    )
)

python --version >nul 2>nul
if not errorlevel 1 (
    python -B "%~dp0server.py" --open-form %site_delivery_mode%
    goto finished
)

echo Python 3.8 or newer is required to start the site.
pause
exit /b 1

:finished
set "site_exit_code=%errorlevel%"
if not "%site_exit_code%"=="0" pause
exit /b %site_exit_code%
