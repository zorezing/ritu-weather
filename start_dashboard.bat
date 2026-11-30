@echo off
REM One-click training dashboard. Double-click, then open
REM http://localhost:8765 in your browser.
REM Auto-pulls git every 30s so the other laptop's finished jobs appear.
cd /d %~dp0
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
start "" http://localhost:8765
python -m training.dashboard --shared-dir runs --port 8765 --sync git
pause
