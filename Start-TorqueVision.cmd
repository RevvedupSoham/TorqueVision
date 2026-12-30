@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py %*
    goto end
)
py -3.12 -V >nul 2>&1
if not errorlevel 1 (
    py -3.12 launch.py %*
    goto end
)
py -3.11 -V >nul 2>&1
if not errorlevel 1 (
    py -3.11 launch.py %*
    goto end
)
python -V >nul 2>&1
if errorlevel 1 (
    echo Install 64-bit Python 3.12 with the Python launcher and try again.
    if /i not "%~1"=="--check" pause
    exit /b 1
)
python launch.py %*
:end
if errorlevel 1 (
    echo Startup failed. See docs\01_Getting_Started.docx for help.
    if /i not "%~1"=="--check" pause
    exit /b 1
)
exit /b 0
