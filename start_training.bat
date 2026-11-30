@echo off
REM One-click training on this laptop. Double-click to start.
REM Uses your computer name as the worker name -- run the same file
REM on the second laptop and the job queue splits itself.
REM
REM If your shared runs folder is not .\runs, edit SHARED below.
set SHARED=runs
cd /d %~dp0
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
echo Starting training worker %COMPUTERNAME% (shared dir: %SHARED%)
echo Dashboard: run start_dashboard.bat, then open http://localhost:8765
python -m training.launcher --worker %COMPUTERNAME% --shared-dir %SHARED%
pause
