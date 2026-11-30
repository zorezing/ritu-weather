# Ritu Weather — Delhi NCR Forecast

A lightweight, free-data weather forecasting project for **Delhi NCR**:
Delhi (Safdarjung/Palam), Gurugram, Noida, Ghaziabad, Faridabad, and Greater Noida.

> Status: **planning / Phase 0**. No model is trained yet and no forecast
> from this repo should be treated as an official warning. Official
> forecasts and warnings come from IMD.

## What this project will do

- Produce +6 h / +12 h / +24 h / +48 h forecasts per NCR city for
  temperature, humidity/dewpoint, wind, and precipitation probability/amount.
- Add Delhi-specific derived products: heat index, fog risk, PM2.5/AQI,
  and ventilation (dispersion) index.
- Verify every model against IMD/CPCB observations — never against
  reanalysis alone — with seasonal and per-city error charts.

## Approach (see docs/PLAN_v2.md)

1. **Phase 0:** Score raw GFS/ECMWF and persistence against IMD/CPCB truth.
2. **Phase 1:** LightGBM MOS baseline (bias-correct the global models).
3. **Phase 4 (gated):** A small ConvGRU "upwind halo" model is built only
   if it beats the MOS baseline by a pre-registered margin on the same
   held-out test period.

## Data

All v1 data sources are free/open. See [DATA_SOURCES.md](DATA_SOURCES.md)
for licenses and attribution. Note: Open-Meteo's free tier is
**non-commercial only**; IMD data terms must be checked per series.

## Layout

```
docs/PLAN_v2.md        Revised Delhi NCR plan (start here)
docs/PLAN_v1_original.md  Original generic India plan, kept for reference
docs/EVALUATION.md     Metrics, splits, and decision gates
configs/delhi_ncr.yaml Forecast points, boxes, leads, variables
src/                   Fetch / features / train / evaluate / predict code
tests/                 Leakage tests (no feature may use future data)
```

## Getting started

Phase 0 (started 2026-11-30):

```bash
pip install -r requirements.txt
python src/fetch_openmeteo.py --start 2024-01-01 --end 2024-12-31
python src/evaluate.py   # writes outputs/phase0_raw_scores.{csv,md}
pytest tests/
```

The first score table uses ERA5 as **interim** truth for plumbing only;
Gate 0 (IMD/CPCB headline truth) is still open — see `docs/PLAN_v2.md`.

Training (Phase 1 MOS now, Phase 4 ConvGRU-lite later) is set up for
two RTX 4050 laptops (6 GB VRAM) training at the same time — one
click per laptop, shared job queue, live dashboard. See
`docs/TRAINING_2LAPTOP.md`:

```bash
pip install -r requirements.txt -r requirements-train.txt
python -m training.launcher --worker laptop-a     # claim + train jobs
python -m training.dashboard --port 8765          # http://localhost:8765
```

On Windows just double-click `start_training.bat` and
`start_dashboard.bat`.

Bare-minimum mode (5 headline jobs — Safdarjung temperature +
dewpoint, +24 h, GFS + ECMWF, plus PM2.5 pollution +24 h):

```bash
python -m training.launcher --worker laptop-a --minimal --once  # x5
```

Pollution: `python src/fetch_airquality.py` fetches CAMS PM2.5/PM10
(interim modelled target); measured CPCB truth via
`src/fetch_cpcb.py` is still blocked from the dev VM — see
`DATA_SOURCES.md`. The pollution trainer
(`training/train_pollution.py`) auto-switches to CPCB when present.
Planned stack: Python 3.11+, `requests`, `xarray`, `lightgbm`,
`scikit-learn`, and PyTorch only if Phase 4 is gated in.

## License

Code license: TBD by the project owner. Data licenses are per-source;
see DATA_SOURCES.md. Weather data by Open-Meteo.com (CC BY 4.0),
Copernicus/ECMWF, NOAA, NASA/JAXA GPM, IMD, and CPCB where used.
