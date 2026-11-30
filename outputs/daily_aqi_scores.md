# Next-day AQI forecaster — December 2024 test

Target: tomorrow's 24h-mean PM2.5 → CPCB AQI/category.
Residual LightGBM over persistence; ECMWF weather +
boundary layer height + ventilation features.
Truth differs by point — see the truth column.

| point | truth | MAE model | MAE persistence | AQI category acc. | (persistence) | alerts TP/FP/FN |
|---|---|---|---|---|---|---|
| delhi_safdarjung | CPCB-measured | 27.2 | 28.1 | 70% | 60% | 11/1/1 |
| delhi_palam | CPCB-measured | 30.3 | 32.3 | 57% | 53% | 12/4/3 |
| gurugram | CPCB-measured | 30.7 | 31.5 | 53% | 57% | 10/1/2 |
| noida | CPCB-measured | 41.0 | 47.9 | 52% | 38% | 9/2/3 |
| ghaziabad | CPCB-measured | 21.9 | 22.5 | 53% | 50% | 3/2/2 |
| faridabad | CPCB-measured | 21.8 | 23.1 | 47% | 43% | 4/1/1 |
| greater_noida | CPCB-measured | 24.6 | 27.3 | 45% | 41% | 4/2/2 |

Mean over 7 point(s) with truth **CPCB-measured**: MAE model 28.2 vs persistence 30.4 µg/m³; category accuracy 54% vs 49%.

Alerts (AQI>300) for Dec 2024: `daily_aqi_alerts_dec2024.csv`.
