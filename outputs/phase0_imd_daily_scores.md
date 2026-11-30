# Phase 0 — Daily scores vs IMD gridded truth (Gate 0 fallback)

Daily Tmax/Tmin/rain-sum from hourly Previous Runs forecasts
(day1 = +24 h, day2 = +48 h) scored against IMD gridded daily
Tmax/Tmin (1 deg) and rainfall (0.25 deg), nearest grid cell.
Persistence = previous day's IMD value. IMD gridded temperature
is a 1-degree cell average, not a station reading — treat as
fallback truth until IMD station data is obtained.

## Delhi Safdarjung cell — MAE by variable/model/lead (all seasons)

| variable | model | 24 | 48 |
| --- | --- | --- | --- |
| rain | ecmwf_ifs025 | 2.65 | 2.49 |
| rain | gfs_seamless | 1.84 | 2.82 |
| rain | persistence | 2.34 | 2.66 |
| tmax | ecmwf_ifs025 | 1.58 | 1.64 |
| tmax | gfs_seamless | 2.17 | 2.48 |
| tmax | persistence | 1.1 | 1.55 |
| tmin | ecmwf_ifs025 | 1.52 | 1.54 |
| tmin | gfs_seamless | 6.07 | 6.17 |
| tmin | persistence | 1.01 | 1.39 |

Full table: `phase0_imd_daily_scores.csv`. IMD data via imdlib
from https://imdpune.gov.in/ ; forecasts by Open-Meteo.com
(CC BY 4.0), non-commercial free tier.
