# Bare-minimum MOS — daily scores vs IMD gridded truth (Dec 2024 test)

Safdarjung temperature MOS (+24 h, residual LightGBM, --minimal run)
aggregated hourly -> daily Tmax/Tmin, scored against IMD gridded
daily Tmax/Tmin (1 deg cell, Gate 0 fallback). Test period only:
2024-12-01..31 (31 days), the same held-out split the MOS models
were scored on vs ERA5-interim. No new training was run.

## MAE (degC) — lower is better

| variable | model | mae |
| --- | --- | --- |
| tmax | mos_ecmwf_ifs025 | 1.94 |
| tmax | mos_gfs_seamless | 3.31 |
| tmax | persistence | 1.15 |
| tmax | raw_ecmwf_ifs025 | 1.55 |
| tmax | raw_gfs_seamless | 1.42 |
| tmin | mos_ecmwf_ifs025 | 1.90 |
| tmin | mos_gfs_seamless | 1.87 |
| tmin | persistence | 1.00 |
| tmin | raw_ecmwf_ifs025 | 2.51 |
| tmin | raw_gfs_seamless | 7.39 |

Full metrics (RMSE, bias, n_days): `mos_minimal_imd_daily_scores.csv`.
Caveats: IMD gridded temp is a 1-degree cell average, not the
Safdarjung station reading; 31 December days only (post-monsoon/
winter onset) — do not quote as annual skill. Forecasts by
Open-Meteo.com (CC BY 4.0), non-commercial free tier; IMD via imdlib.
