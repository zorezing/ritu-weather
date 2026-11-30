# Evaluation Protocol

## Truth hierarchy

1. IMD station observations (Safdarjung, Palam)
2. CPCB station observations (air quality)
3. IMD gridded rainfall/temperature
4. NASA IMERG (rain only)
5. ERA5 — last resort only, always flagged in results

## Baselines (always reported)

Persistence, raw GFS, raw ECMWF, Ridge MOS, LightGBM MOS, and
(later, if gated in) the ConvGRU halo model.

## Metrics

- Continuous (T, RH, wind, PM2.5): MAE, RMSE, mean bias — by lead
  (+6/+12/+24/+48 h), by city, by season (Winter Jan-Feb,
  Pre-monsoon Mar-May, Monsoon Jun-Sep, Post-monsoon Oct-Dec).
- Rain: POD, FAR, CSI at >0.5 mm and >10 mm; Brier score and
  reliability diagram for precipitation probability.
- AQI: PM2.5 MAE and CPCB NAQI category accuracy.

## Splits and leakage rules

- Chronological splits only. Never shuffle hourly weather data.
- Normalization statistics computed on the training split only.
- No feature may use information from after the forecast issue time.
  Add a test in `tests/` for every new feature family.

## Decision gates

- **Gate 1 (MOS):** LightGBM MOS must beat raw GFS/ECMWF on test
  T2m MAE at +24 h in every season before neural work starts.
- **Gate 3 (ConvGRU, pre-register before training):** Must beat
  LightGBM MOS on the same held-out test period and truth by
  >=5% T2m MAE at +24 h, with no worse rain Brier score.
  If it fails, ship MOS and publish the negative result.
