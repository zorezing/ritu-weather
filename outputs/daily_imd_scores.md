# Daily Tmax/Tmin MOS trained directly on IMD (Dec 2024 test)

All 7 points, +24 h. Target = IMD gridded daily Tmax/Tmin
(1-degree cell, Gate 0 fallback). Variants: 2024only
(train Jan-Sep 2024) vs 2023plus (adds 2023; ECMWF has
no 2023 Previous Runs data, so ECMWF stays 2024-only).
MAE averaged over the 7 points:

| variant | variable | model | mean MAE (°C) | points beating persistence |
|---|---|---|---|---|
| 2023plus | tmax | daily_mos_ecmwf_ifs025 | 1.27 | 2/7 |
| 2023plus | tmax | daily_mos_gfs_seamless | 1.16 | 4/7 |
| 2023plus | tmin | daily_mos_ecmwf_ifs025 | 1.48 | 0/7 |
| 2023plus | tmin | daily_mos_gfs_seamless | 1.08 | 2/7 |
| 2024only | tmax | daily_mos_ecmwf_ifs025 | 1.27 | 2/7 |
| 2024only | tmax | daily_mos_gfs_seamless | 2.27 | 0/7 |
| 2024only | tmin | daily_mos_ecmwf_ifs025 | 1.48 | 0/7 |
| 2024only | tmin | daily_mos_gfs_seamless | 2.38 | 0/7 |
| 2023plus | tmax | persistence | 1.15 | - |
| 2023plus | tmax | raw_ecmwf_ifs025 | 1.93 | - |
| 2023plus | tmax | raw_gfs_seamless | 1.39 | - |
| 2023plus | tmin | persistence | 1.00 | - |
| 2023plus | tmin | raw_ecmwf_ifs025 | 1.62 | - |
| 2023plus | tmin | raw_gfs_seamless | 5.96 | - |
| 2024only | tmax | persistence | 1.15 | - |
| 2024only | tmax | raw_ecmwf_ifs025 | 1.93 | - |
| 2024only | tmax | raw_gfs_seamless | 1.39 | - |
| 2024only | tmin | persistence | 1.00 | - |
| 2024only | tmin | raw_ecmwf_ifs025 | 1.62 | - |
| 2024only | tmin | raw_gfs_seamless | 5.96 | - |

Per-point detail: `daily_imd_scores.csv`.
Caveats: 31 December days only; IMD gridded is a
1-degree cell average, not station readings.
