@echo off
REM One-click training dashboard. Double-click, then open
REM http://localhost:8765 in your browser.
set SHARED=runs
cd /d %~dp0
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
start "" http://localhost:8765
python -m training.dashboard --shared-dir %SHARED% --port 8765
pause
