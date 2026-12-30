@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
if not exist ".venv\tv-ready" (
    echo Installing local dependencies. This may take several minutes.
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
    echo ready > ".venv\tv-ready"
)
echo Starting TorqueVision. Keep this window open. Press Ctrl+C to stop.
".venv\Scripts\python.exe" app.py --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check the error above and the Windows instructions in README.md.
pause
exit /b 1
