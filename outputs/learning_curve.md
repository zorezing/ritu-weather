# Learning curve — test score vs training-data size

Bare-minimum jobs retrained with increasing training data;
test set fixed (Dec 2024) so scores are comparable. Truth:
ERA5-interim for MOS, CAMS-interim for PM2.5 (see Gate 0).
Full record: `learning_curve.csv` / `runs/metrics/learning_curve.jsonl`.

| job | train < | n_train | MAE | baseline MAE | bias |
|---|---|---|---|---|---|
| mos-delhi_safdarjung-dew_point_2m-24h-ecmwf_ifs025 | 2024-04-01 | 745 | 0.84 | 0.79 | +0.50 |
| mos-delhi_safdarjung-dew_point_2m-24h-ecmwf_ifs025 | 2024-06-01 | 2209 | 0.82 | 0.79 | -0.20 |
| mos-delhi_safdarjung-dew_point_2m-24h-ecmwf_ifs025 | 2024-08-01 | 3673 | 1.01 | 0.79 | +0.73 |
| mos-delhi_safdarjung-dew_point_2m-24h-ecmwf_ifs025 | 2024-10-01 | 5137 | 0.84 | 0.79 | +0.42 |
| mos-delhi_safdarjung-dew_point_2m-24h-gfs_seamless | 2024-04-01 | 1735 | 1.95 | 9.53 | +0.62 |
| mos-delhi_safdarjung-dew_point_2m-24h-gfs_seamless | 2024-06-01 | 3199 | 2.30 | 9.53 | -0.22 |
| mos-delhi_safdarjung-dew_point_2m-24h-gfs_seamless | 2024-08-01 | 4663 | 2.11 | 9.53 | +1.28 |
| mos-delhi_safdarjung-dew_point_2m-24h-gfs_seamless | 2024-10-01 | 6127 | 2.12 | 9.53 | +1.28 |
| mos-delhi_safdarjung-temperature_2m-24h-ecmwf_ifs025 | 2024-04-01 | 745 | 0.61 | 0.67 | -0.08 |
| mos-delhi_safdarjung-temperature_2m-24h-ecmwf_ifs025 | 2024-06-01 | 2209 | 0.66 | 0.67 | -0.13 |
| mos-delhi_safdarjung-temperature_2m-24h-ecmwf_ifs025 | 2024-08-01 | 3673 | 0.66 | 0.67 | -0.20 |
| mos-delhi_safdarjung-temperature_2m-24h-ecmwf_ifs025 | 2024-10-01 | 5137 | 0.63 | 0.67 | -0.19 |
| mos-delhi_safdarjung-temperature_2m-24h-gfs_seamless | 2024-04-01 | 1735 | 3.32 | 3.77 | -3.15 |
| mos-delhi_safdarjung-temperature_2m-24h-gfs_seamless | 2024-06-01 | 3199 | 2.97 | 3.77 | -2.79 |
| mos-delhi_safdarjung-temperature_2m-24h-gfs_seamless | 2024-08-01 | 4663 | 1.67 | 3.77 | -0.40 |
| mos-delhi_safdarjung-temperature_2m-24h-gfs_seamless | 2024-10-01 | 6127 | 2.10 | 3.77 | -1.69 |
| pollution-delhi_safdarjung-pm2_5-24h | 2024-04-01 | 745 | 32.23 | nan | -9.95 |
| pollution-delhi_safdarjung-pm2_5-24h | 2024-06-01 | 2209 | 32.31 | nan | -14.13 |
| pollution-delhi_safdarjung-pm2_5-24h | 2024-08-01 | 3673 | 38.29 | nan | -31.91 |
| pollution-delhi_safdarjung-pm2_5-24h | 2024-10-01 | 5137 | 32.54 | nan | -6.02 |
