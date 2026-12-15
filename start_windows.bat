@echo off
cd /d "%~dp0"
py -3 -m pip install -r requirements.txt || goto fail
py -3 -m playwright install chromium || goto fail
start "" /min cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:8000/"
py -3 server.py
:fail
pause
