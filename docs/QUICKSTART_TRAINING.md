# Quickstart: train the bare-minimum jobs and get graphs

Windows laptops, repo at `D:\games\project\ritu-weather`.
Everything below is the bare-minimum scope (5 jobs: Safdarjung
temperature + dewpoint for GFS/ECMWF, plus PM2.5). No GPU needed.

## 1. Update and install (once per laptop)

```powershell
cd D:\games\project\ritu-weather
git pull
.venv\Scripts\activate
pip install -r requirements-mos-minimal.txt
```

That minimal file is enough for the 5 bare-minimum jobs and
includes `truststore` (fixes the Windows SSL/antivirus fetch
error) and `matplotlib` (learning-curve graphs). The full
`requirements.txt` also works but pulls the heavier Phase 2 stack.

## 2. Data (one laptop only, then copy the `data\` folder to the other)

```powershell
python src\fetch_openmeteo.py --start 2024-01-01 --end 2024-12-31
python src\fetch_airquality.py --points delhi_safdarjung
```

Finished files are skipped automatically, so re-running is safe.
Safdarjung alone is enough to start; the rest can finish later.

## 3. Train the bare-minimum jobs

Laptop 1:

```powershell
python -m training.launcher --worker laptop1 --shared-dir runs --sync git --minimal
```

Laptop 2 (same, different name):

```powershell
python -m training.launcher --worker laptop2 --shared-dir runs --sync git --minimal
```

The two laptops split the 5 jobs between themselves via git —
no setup needed. Each job takes a few seconds. Check status
anytime with `--list` instead of training.

If only one laptop is on, it does all 5 jobs itself. If the
other laptop claimed a job but never finished (e.g. it was
switched off), the running laptop automatically takes the job
over after 15 minutes (`--claim-timeout-minutes` to change).
When everything is done the launcher exits on its own — no
more endless "waiting" message.

Do NOT double-click `start_training.bat` — that runs the full
112-job queue, not the bare minimum.

## 4. Learning curve + graphs

```powershell
python -m training.learning_curve --shared-dir runs
```

This retrains the 5 jobs with growing amounts of training data
(Apr/Jun/Aug/Oct 2024 cutoffs) against the fixed Dec 2024 test
set and records every run. Outputs land in `outputs\`:

- `learning_curve.png` — the graph (test error vs training size)
- `learning_curve.csv` — every recorded run, spreadsheet-ready
- `learning_curve.md` — summary table

Records append to `runs\metrics\learning_curve.jsonl` and sync
via git, so re-running later (more data, other laptop) extends
the same record. Regenerate graphs from existing records only:

```powershell
python -m training.learning_curve --shared-dir runs --plot-only
```

## 5. Watch it live (optional)

```powershell
python -m training.dashboard --shared-dir runs --sync git
```

Open http://localhost:8765 — shows both laptops, job progress,
and results vs baselines. It auto-pulls git every 30 s, so the
other laptop's finished jobs appear on their own.
