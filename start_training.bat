@echo off
REM One-click training on this laptop. Double-click to start.
REM Uses your computer name as the worker name -- run the same file
REM on the second laptop and the job queue splits itself.
REM
REM Sync between laptops is via git (claims/results/metrics only).
REM Set SYNC=none if you use a shared folder instead of git.
set SYNC=git
cd /d %~dp0
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
echo Starting training worker %COMPUTERNAME% (sync: %SYNC%)
echo Dashboard: run start_dashboard.bat, then open http://localhost:8765
python -m training.launcher --worker %COMPUTERNAME% --shared-dir runs --sync %SYNC%
pause
