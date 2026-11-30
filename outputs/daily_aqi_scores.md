# Next-day AQI forecaster — December 2024 test

Truth: **CAMS-interim (modelled, NOT measured)**. Target: tomorrow's 24h-mean
PM2.5 → CPCB AQI/category. Residual LightGBM over
persistence; ECMWF weather + boundary layer height +
ventilation features.

| point | MAE model | MAE persistence | AQI category acc. | (persistence) | alerts TP/FP/FN |
|---|---|---|---|---|---|
| delhi_safdarjung | 24.0 | 25.7 | 70% | 67% | 11/0/2 |
| delhi_palam | 23.5 | 25.7 | 70% | 67% | 10/0/3 |
| gurugram | 24.0 | 25.7 | 73% | 67% | 11/0/2 |
| noida | 25.2 | 25.7 | 67% | 67% | 11/1/2 |
| ghaziabad | 23.8 | 24.6 | 50% | 50% | 7/2/3 |
| faridabad | 24.8 | 25.7 | 67% | 67% | 10/0/3 |
| greater_noida | 24.2 | 24.5 | 60% | 60% | 8/2/3 |

Mean MAE: model 24.2 vs persistence 25.3 µg/m³. Mean category accuracy: 65% vs 63%.
Alerts (AQI>300) for Dec 2024: `daily_aqi_alerts_dec2024.csv`.
