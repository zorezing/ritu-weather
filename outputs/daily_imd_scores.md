# Daily Tmax/Tmin MOS trained directly on IMD (Dec 2024 test)

Safdarjung, +24 h. Target = IMD gridded daily Tmax/Tmin
(1-degree cell, Gate 0 fallback). Residual over each raw
model's daily aggregate. Same split as hourly MOS.

| variable | model | MAE (°C) | bias |
|---|---|---|---|
| tmax | daily_mos_ecmwf_ifs025 | 1.03 | +0.42 |
| tmax | persistence | 1.15 | +0.36 |
| tmax | persistence | 1.15 | +0.36 |
| tmax | raw_gfs_seamless | 1.42 | +0.85 |
| tmax | raw_ecmwf_ifs025 | 1.55 | -0.83 |
| tmax | daily_mos_gfs_seamless | 2.45 | -1.46 |
| tmin | persistence | 1.00 | +0.00 |
| tmin | persistence | 1.00 | +0.00 |
| tmin | daily_mos_ecmwf_ifs025 | 2.04 | +1.67 |
| tmin | raw_ecmwf_ifs025 | 2.51 | +2.32 |
| tmin | daily_mos_gfs_seamless | 2.70 | +2.02 |
| tmin | raw_gfs_seamless | 7.39 | +7.39 |

Caveats: 31 December days only; IMD gridded is a
1-degree cell average, not the station reading.
