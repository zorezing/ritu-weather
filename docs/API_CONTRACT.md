# API contract (v1 draft) — what the application receives

Draft for review by the application team. The website/backend
serves JSON over HTTPS; the app and widgets only render it.
Base URL placeholder: `https://api.ritu-weather.example`
(final domain TBD). All times ISO-8601 with timezone
(`Asia/Kolkata`). All responses include `issued_at` so clients
can show data freshness.

## Endpoints

### GET /v1/points
List of forecast points.

```json
{
  "points": [
    {"id": "delhi_safdarjung", "name": "Delhi Safdarjung",
     "lat": 28.58, "lon": 77.21, "headline": true},
    {"id": "delhi_palam", "name": "Delhi Palam",
     "lat": 28.56, "lon": 77.10, "headline": false}
  ]
}
```

### GET /v1/forecast/{point_id}
Full forecast bundle for one point: hourly corrected values
for the next 48 h, plus decision products.

```json
{
  "point_id": "delhi_safdarjung",
  "issued_at": "2026-11-30T18:00:00+05:30",
  "source_models": ["gfs_seamless", "ecmwf_ifs025"],
  "truth_basis": "ERA5-interim",
  "hourly": [
    {
      "valid_time": "2026-12-01T06:00:00+05:30",
      "lead_hours": 12,
      "temperature_2m": {"value": 11.2, "raw_value": 15.8,
                         "correction": -4.6, "unit": "°C",
                         "model": "gfs_seamless"},
      "dew_point_2m":   {"value": 9.8, "raw_value": 4.1,
                         "correction": 5.7, "unit": "°C",
                         "model": "gfs_seamless"},
      "relative_humidity_2m": {"value": 91, "unit": "%"},
      "wind_speed_10m": {"value": 6.5, "unit": "km/h"},
      "precipitation":  {"value": 0.0, "unit": "mm",
                         "probability": 0.05},
      "pm2_5": {"value": 285, "unit": "µg/m³",
                "aqi": 342, "aqi_category": "Very Poor"}
    }
  ],
  "daily": [
    {"date": "2026-12-01", "tmax": 24.1, "tmin": 10.8,
     "unit": "°C", "rain_mm": 0.0}
  ],
  "decision_products": {
    "fog_risk": {"level": "high", "window": "04:00-09:00",
                 "basis": "temp-dewpoint spread < 1.5°C"},
    "heat_stress": {"level": "low", "heat_index_max": 26.4,
                    "unit": "°C"},
    "aqi_tomorrow": {"category": "Very Poor", "pm2_5_mean": 268}
  }
}
```

Field notes:
- `value` = corrected forecast (what the app shows).
- `raw_value` + `correction` = the uncorrected global-model
  value and our adjustment. Exposed so the app can show
  "corrected from 15.8 °C" if desired; optional in UI.
- `truth_basis` = which truth the correction model was
  trained/verified against (`ERA5-interim`, `CAMS-interim`,
  `IMD`, `CPCB`). UI must label interim-based accuracy
  claims as provisional.
- `probability` fields are optional in v1; uncertainty
  quantification is a later addition.

### GET /v1/forecast/{point_id}/{variable}
Single-variable slice (for lightweight widget fetches).
`variable` ∈ temperature_2m, dew_point_2m,
relative_humidity_2m, wind_speed_10m, precipitation, pm2_5.
Returns the same hourly objects filtered to that variable.

### GET /v1/scorecard
Published verification numbers (raw vs corrected), so app and
website always agree.

```json
{
  "updated_at": "2026-11-30T18:00:00+05:30",
  "entries": [
    {"point_id": "delhi_safdarjung", "variable": "temperature_2m",
     "lead_hours": 24, "model": "gfs_seamless",
     "truth": "IMD-gridded-daily", "test_period": "2024-12",
     "mae_raw": 7.39, "mae_corrected": 1.97, "unit": "°C",
     "note": "daily Tmin"}
  ]
}
```

## Client guidance

- Cache the last successful response; widgets render from
  cache when offline and show `issued_at` age.
- Refresh cadence: hourly is enough (models update ~4×/day).
- Handle unknown fields gracefully (additive changes within
  v1); breaking changes bump to /v2.
- Errors: standard HTTP codes; body `{"error": "..."}`.
- No auth in v1 draft; API keys to be decided before launch.

## Open items for joint decision

- Final domain/hosting for the API.
- Whether `raw_value`/`correction` are shown in the app UI.
- AQI computation: Indian NAQI breakpoints (assumed) vs US AQI.
- WhatsApp notifier: separate service reading this API.
