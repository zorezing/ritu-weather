# Next-day AQI forecaster — December 2024 test

Target: tomorrow's 24h-mean PM2.5 → CPCB AQI/category.
Residual LightGBM over persistence; ECMWF weather +
boundary layer height + ventilation features.
Truth differs by point — see the truth column.

| point | truth | MAE model | MAE persistence | AQI category acc. | (persistence) | alerts TP/FP/FN |
|---|---|---|---|---|---|---|
| delhi_safdarjung | CAMS-interim (modelled, NOT measured) | 25.2 | 25.7 | 67% | 67% | 11/1/2 |
| delhi_palam | CAMS-interim (modelled, NOT measured) | 25.5 | 25.7 | 67% | 67% | 11/1/2 |
| gurugram | CAMS-interim (modelled, NOT measured) | 25.3 | 25.7 | 67% | 67% | 11/1/2 |
| noida | CAMS-interim (modelled, NOT measured) | 25.2 | 25.7 | 67% | 67% | 11/1/2 |
| ghaziabad | CAMS-interim (modelled, NOT measured) | 24.6 | 24.6 | 50% | 50% | 7/2/3 |
| faridabad | CAMS-interim (modelled, NOT measured) | 25.4 | 25.7 | 67% | 67% | 11/1/2 |
| greater_noida | CAMS-interim (modelled, NOT measured) | 24.5 | 24.5 | 60% | 60% | 8/2/3 |

Mean over 7 point(s) with truth **CAMS-interim (modelled, NOT measured)**: MAE model 25.1 vs persistence 25.3 µg/m³; category accuracy 63% vs 63%.

Alerts (AQI>300) for Dec 2024: `daily_aqi_alerts_dec2024.csv`.
