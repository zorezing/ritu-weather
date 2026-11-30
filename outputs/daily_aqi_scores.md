# Next-day AQI forecaster — December 2024 test

Target: tomorrow's 24h-mean PM2.5 → CPCB AQI/category.
Residual LightGBM over persistence; ECMWF weather +
boundary layer height + ventilation features.
Truth differs by point — see the truth column.

| point | truth | MAE model | MAE persistence | AQI category acc. | (persistence) | alerts TP/FP/FN |
|---|---|---|---|---|---|---|
| delhi_safdarjung | CPCB-measured | 26.8 | 28.1 | 67% | 60% | 11/1/1 |
| delhi_palam | CPCB-measured | 30.9 | 32.3 | 57% | 53% | 12/4/3 |
| gurugram | CPCB-measured | 27.6 | 28.9 | 56% | 56% | 9/0/2 |
| noida | CPCB-measured | 42.2 | 45.6 | 54% | 38% | 5/1/1 |
| ghaziabad | CPCB-measured | 22.3 | 22.5 | 47% | 50% | 3/2/2 |
| faridabad | CPCB-measured | 20.1 | 19.5 | 52% | 57% | 3/1/0 |
| greater_noida | CPCB-measured | 24.4 | 26.0 | 46% | 46% | 4/1/1 |

Mean over 7 point(s) with truth **CPCB-measured**: MAE model 27.7 vs persistence 29.0 µg/m³; category accuracy 54% vs 52%.

Alerts (AQI>300) for Dec 2024: `daily_aqi_alerts_dec2024.csv`.
