# API contract (v1 draft) — what the application receives

## IMPLEMENTED: GET /api/forecast.json (feed version 1)

**Live now** at `https://ritu-air-ncr.vercel.app/api/forecast.json`
(static file, Vercel project `ritu-air-ncr`). This is the only
endpoint that exists today. The website home page reads this same
file, so the app and the site always show the same numbers.

Produced by `src/predict_live.py` (writes `web/api/forecast.json`),
then deployed with `cd web && vercel --prod`. It updates only when
someone re-runs and redeploys (no schedule yet).

Response headers (set in `web/vercel.json`):

```
Cache-Control: no-cache, max-age=0, must-revalidate
Access-Control-Allow-Origin: *
Content-Type: application/json; charset=utf-8
```

Body (all keys always present; values may be `null` as stated):

```json
{
  "version": 1,
  "issued": "2026-12-01T03:03+05:30",
  "forecast_for": "2026-12-01",
  "truth_note": "Experimental. Today = CPCB measured PM2.5, last 24 h (via OpenAQ). ...",
  "points": [
    {
      "id": "greater_noida",
      "name": "Greater Noida",
      "station": "Knowledge Park - III, Greater Noida - UPPCB (CPCB site_1541)",
      "status": "ok",
      "today_aqi": 317,
      "today_category": "Very Poor",
      "tomorrow_aqi": 313,
      "tomorrow_category": "Very Poor",
      "alert": "Very Poor air forecast for Greater Noida on 2026-12-01 (AQI 313). Limit time outdoors; ...",
      "data_until": "2026-11-30T19:00+05:30",
      "forecast_for": "2026-12-01"
    }
  ]
}
```

| field | type | meaning |
|---|---|---|
| `version` | int | Feed version, `1`. A breaking change bumps it; additive fields do not. |
| `issued` | string, ISO-8601 +05:30 | When the file was generated. |
| `forecast_for` | string `YYYY-MM-DD` or null | Most common per-point `forecast_for`; null if no point has data. |
| `truth_note` | string | Plain-language caveat; show it in the app. |
| `points` | array, always 7 items, fixed order | One per point in `configs/delhi_ncr.yaml`. |
| `points[].id` | string | Stable id (`delhi_safdarjung`, `delhi_palam`, `gurugram`, `noida`, `ghaziabad`, `faridabad`, `greater_noida`). |
| `points[].name` | string | Display name. |
| `points[].station` | string | CPCB station used as truth. |
| `points[].status` | `"ok"` or `"no data"` | `"no data"` = station had < 18 valid hours in its last 24 h, or nothing in the last 12 h. Never guessed. |
| `points[].today_aqi` | int or null | CPCB AQI (PM2.5 sub-index) of the measured 24 h mean ending at `data_until`. Null when `"no data"`. |
| `points[].today_category` | string or null | Good / Satisfactory / Moderate / Poor / Very Poor / Severe. |
| `points[].tomorrow_aqi` | int or null | Forecast AQI for the 24 h after `data_until`. Null when `"no data"`. |
| `points[].tomorrow_category` | string or null | As above. |
| `points[].alert` | string or null | Alert text when `tomorrow_aqi` > 300; **null otherwise, including when there is no data**. No probabilities. |
| `points[].data_until` | string ISO-8601 or null | End of the last hourly station value used (anchor). Show it: CPCB data arrives in batches, so "tomorrow" can start in the past. |
| `points[].forecast_for` | string `YYYY-MM-DD` or null | Calendar date mostly covered by this point's forecast window. |

Semantics: "today" = measured 24 h ending at `data_until`;
"tomorrow" = model forecast of the following 24 h. AQI = CPCB
breakpoints, PM2.5 sub-index only (official city AQI also
includes PM10 and many stations, so it usually reads higher).
Experimental: in the Dec 2024 test the model was only modestly
better than "tomorrow = today" (see `outputs/daily_aqi_scores.md`).

---

## PLANNED (not implemented): the /v1/... endpoints below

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
