# Source modules (planned)

- `fetch_openmeteo.py` — Previous Runs, Archive, Ensemble, Air Quality APIs
- `fetch_cpcb.py` — CPCB CAAQMS stations (data.gov.in / vayuayan)
- `fetch_imd.py` — IMD gridded rainfall/temperature (imdlib)
- `fetch_gfs.py` — NOAA GFS from AWS Open Data (unsigned boto3)
- `fetch_era5.py` — Copernicus CDS requests (ERA5 halo, ERA5-Land inner)
- `features.py` — Halo sector means, calendar encodings, derived indices
- `train_mos.py` — LightGBM MOS per target/lead
- `evaluate.py` — Baselines, seasonal/per-city metrics, rain scores
- `predict_live.py` — 6-hourly live inference aligned to GFS cycles

Phase 0 implements the fetch modules and raw-baseline scoring first.
No production logic lives in notebooks.

## Implemented

- `fetch_openmeteo.py` — Previous Runs (GFS/ECMWF at +24 h/+48 h fixed
  leads) + Archive/ERA5 interim truth for all config points, monthly
  chunks, cached as `data/openmeteo/*.csv.gz` (gitignored).
- `evaluate.py` — raw GFS/ECMWF/persistence scoring by point, lead,
  variable and season; writes `outputs/phase0_raw_scores.{csv,md}`.
  ERA5 is interim truth only until Gate 0 (IMD/CPCB truth) is wired in.
