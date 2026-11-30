# Next-day AQI forecaster — December 2024 test

Truth: **CAMS-interim (modelled, NOT measured)**. Target: tomorrow's 24h-mean
PM2.5 → CPCB AQI/category. Residual LightGBM over
persistence; ECMWF weather + boundary layer height +
ventilation features.

| point | MAE model | MAE persistence | AQI category acc. | (persistence) | alerts TP/FP/FN |
|---|---|---|---|---|---|
| delhi_safdarjung | 25.1 | 25.7 | 63% | 67% | 10/1/3 |
| delhi_palam | 25.7 | 25.7 | 67% | 67% | 11/1/2 |
| gurugram | 25.2 | 25.7 | 67% | 67% | 11/1/2 |
| noida | 25.8 | 25.7 | 63% | 67% | 11/1/2 |
| ghaziabad | 24.2 | 24.6 | 50% | 50% | 7/2/3 |
| faridabad | 25.1 | 25.7 | 63% | 67% | 10/1/3 |
| greater_noida | 24.3 | 24.5 | 63% | 60% | 8/2/3 |

Mean MAE: model 25.1 vs persistence 25.3 µg/m³. Mean category accuracy: 62% vs 63%.
Alerts (AQI>300) for Dec 2024: `daily_aqi_alerts_dec2024.csv`.
