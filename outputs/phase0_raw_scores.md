# Phase 0 — Raw baseline scores (INTERIM truth)

Period: 2024-01-01 to 2024-12-31. Leads: +24 h / +48 h (Previous Runs day1/day2).
Truth: Open-Meteo Archive (ERA5) — **interim plumbing truth only**.
Gate 0 is still open: headline skill must be re-scored against
IMD/CPCB observations before any number here is quoted as Delhi
forecast skill (docs/PLAN_v2.md, docs/EVALUATION.md).

## Headline: Delhi Safdarjung temperature_2m MAE (°C)

| model | lead_hours | all | monsoon | post_monsoon | pre_monsoon | winter |
| --- | --- | --- | --- | --- | --- | --- |
| ecmwf_ifs025 | 24 | 0.81 | 0.88 | 0.66 | 0.89 | 0.72 |
| ecmwf_ifs025 | 48 | 0.92 | 0.99 | 0.76 | 1.0 | 0.81 |
| gfs_seamless | 24 | 4.36 | 4.31 | 4.38 | 4.44 | 4.27 |
| gfs_seamless | 48 | 4.59 | 4.27 | 4.58 | 5.01 | 4.64 |
| persistence | 24 | 1.17 | 1.17 | 0.83 | 1.45 | 1.27 |
| persistence | 48 | 1.58 | 1.54 | 1.18 | 1.97 | 1.66 |

Full tidy table: `phase0_raw_scores.csv` (point × variable × model × lead × season; rain rows also carry
POD/FAR/CSI at >0.5 mm and >10 mm hourly thresholds).

Baselines: raw GFS (`gfs_seamless`), raw ECMWF (`ecmwf_ifs025`),
persistence (truth at issue time). Weather data by
Open-Meteo.com (CC BY 4.0), non-commercial free tier.
