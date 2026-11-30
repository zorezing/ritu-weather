# AGENTS.md — rules for AI assistants working in this repo

ritu-weather: locally bias-corrected weather + air-quality
forecasts for 7 Delhi NCR points. LightGBM MOS correctors over
GFS/ECMWF, verified against IMD/CPCB. Read `docs/PROJECT.md`
and `docs/HANDOFF_FOR_APP_TEAM.md` before changing anything.

## Ownership boundaries

**Model side (do not modify without the model owner's approval):**
- `src/` — data fetchers and scoring scripts
- `training/` — job queue, MOS/pollution trainers, launcher,
  dashboard, learning-curve recorder
- `configs/` — points (`delhi_ncr.yaml`) and training settings
- `tests/` — leakage and sharding tests

**Application side (free to build):**
- `app/` — mobile app + widgets (new; does not exist yet)
- `api/` — HTTP API server implementing `docs/API_CONTRACT.md`
  (new; does not exist yet). Read model outputs from
  `runs/results/*.json` and `outputs/*.csv`; never retrain or
  recompute corrections in the API layer.

**Never touch:**
- `runs/claims/`, `runs/results/`, `runs/metrics/` — live
  git-synced training state shared by two laptops. Writing
  here corrupts job coordination.
- `data/` — downloaded datasets (large, gitignored). Fetchers
  in `src/` own this directory.
- `outputs/` generated files — regenerate via scripts
  (`src/evaluate.py`, `training/learning_curve.py`,
  `src/presentation_graphs.py`), never hand-edit numbers.
- Any `*.muse-github-snapshot-sync.json` — sync metadata,
  lives outside the repo, never commit it.

## Invariants (breaking these invalidates results)

1. Chronological splits only: train <2024-10-01, validate
   Oct–Nov, test Dec 2024. Never random/shuffled splits.
2. MOS targets are residuals (truth − raw forecast), never
   absolute values. (Absolute training failed: ECMWF dewpoint
   MAE 4.18 vs raw 1.06.)
3. Features come only from forecasts + calendar + static
   point data, plus approved past-observation exceptions:
   persistence = truth at (valid_time − lead_hours), and
   observed covariates (e.g. ERA5 boundary layer height,
   wind) lagged so every hour used is before issue time
   (daily AQI models use previous-day aggregates). Same-day
   observed aggregates are leakage. Live operation needs a
   recent-observations feed. Any other truth-derived
   feature is leakage.
4. Truth labelling: IMD/CPCB = headline truth. ERA5/CAMS =
   interim stand-ins; any score or UI text using them must
   say so. Never quote ERA5 scores as Delhi skill.
5. Bare-minimum scope: the 5 minimal jobs only. Do not run
   the full 112-job sweep or large training runs without
   explicit human approval.
6. December 2024 test set is sacred: never train on it,
   never tune on it.
7. ConvGRU is gated (≥5% better than MOS on the same test)
   — do not start Phase 2/4 work without approval.

## Commands (model side, for reference)

```bash
python src/fetch_openmeteo.py --start 2024-01-01 --end 2024-12-31
python src/fetch_airquality.py --points delhi_safdarjung
python -m training.launcher --worker <name> --shared-dir runs --sync git --minimal
python -m training.learning_curve --shared-dir runs
python -m training.dashboard --shared-dir runs --sync git   # http://localhost:8765
python src/presentation_graphs.py
python src/flowchart.py
```

## Conventions

- Python 3.12+ (laptops run 3.14 venv); pandas/numpy/requests/
  pyyaml/lightgbm. Paths are repo-root relative.
- Generated artifacts go in `outputs/`; training state in
  `runs/`; docs in `docs/`.
- Docs explain in both technical and plain language.
- Commit/push via the team's GitHub flow; keep changes scoped
  to your side (model vs app) unless coordinated.
