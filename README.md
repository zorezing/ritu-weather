# Ritu Weather: tomorrow's air quality for 7 areas of Delhi NCR

**Next-day AQI forecasts per area, delivered the evening before as plain-language alerts on a website
and an Android home-screen widget. Every forecast is checked against real CPCB measurements, and the
scorecard is public, including where we lose.**

Built for the **MoES hackathon problem "Air Pollution and Weather Forecasting, Delhi NCR"** (shortlisted).

| Required feature | Status | Where |
|---|---|---|
| Next-day AQI / PM2.5 forecaster with weather features | ✅ built | [`src/train_daily_aqi.py`](src/train_daily_aqi.py), [`src/predict_live.py`](src/predict_live.py) |
| Error chart | ✅ built | [December replay page](https://ritu-air-ncr.vercel.app/december.html), [`outputs/presentation/`](outputs/presentation/) |
| Alert when the forecast crosses a threshold | ✅ built | AQI > 300 (Very Poor) on the website, widget and notification |

### Try it

- **Website (live forecast):** https://ritu-air-ncr.vercel.app
- **December 2024 replay + error chart + scorecard:** https://ritu-air-ncr.vercel.app/december.html
- **JSON feed (used by both the website and the app):** https://ritu-air-ncr.vercel.app/api/forecast.json
- **Android app + widget:** source in [`android/`](android/); build and install steps in [`android/README.md`](android/README.md)

<p>
  <img src="docs/images/website_live.png" alt="Live forecast website: 7 area cards with today's measured AQI and the next-24-hour forecast" width="62%">
  <img src="docs/images/android_app.png" alt="Ritu Air Android app: 7 areas with Now and Next 24 h AQI and category colours" width="30%">
</p>
<sub>Website and Android app, screenshots from 1 Dec 2026 (the website forecast has been refreshed since).</sub>

> **Honest status:** this is a research demo, not a health service. The model is only **slightly better
> than "tomorrow = today"**, and the official IITM forecast is **more accurate** for Delhi's city-wide
> category (see [Results](#results)). What we add is the *last mile*: per-area forecasts, plain-language
> alerts on phones, and an open scorecard.

---

## How it works

Pollution sources in Delhi don't change much from one day to the next. **The weather decides whether
smoke clears or gets trapped**: on cold, still winter nights the air mixes only a few hundred metres
high and smog builds up. So for each of the 7 areas, the model combines:

1. **Today's real PM2.5** from the area's nearest CPCB monitoring station
2. **The ECMWF weather forecast** (temperature, dewpoint, wind, rain)
3. **How high the air was mixing** (boundary-layer height) and the ventilation index (wind × mixing height)

```mermaid
flowchart LR
    A["CPCB station PM2.5<br/>(7 areas)"] --> M
    B["ECMWF weather forecast<br/>(Open-Meteo)"] --> M
    C["Boundary-layer height + wind<br/>(previous day)"] --> M
    M["LightGBM model per area<br/>predicts the change from today"] --> P["Next-24 h PM2.5<br/>→ CPCB AQI + category"]
    P --> F["/api/forecast.json<br/>(one feed)"]
    F --> W["Website"]
    F --> D["Android app, widget,<br/>notification"]
    P --> S["Scored next day vs CPCB<br/>(error chart, scorecard)"]
```

**Model in one table**

| | |
|---|---|
| Method | LightGBM (gradient-boosted trees), **one small model per area**, predicting the *change* from today's PM2.5 (residual over persistence). This is an established method (MOS-style correction); we don't claim a new algorithm. |
| Size | 4–45 trees per area; kilobytes; trains in seconds on a laptop CPU |
| Features | Today's PM2.5 mean and max, yesterday's mean, 7-day mean; ECMWF day-1 forecast temperature (mean/min), dewpoint, wind speed and rain; previous-day boundary-layer height (mean/min), wind and ventilation; day of year |
| Output | 24 h mean PM2.5 → official **CPCB AQI** (PM2.5 sub-index) → Good / Satisfactory / Moderate / Poor / Very Poor / Severe |
| Alert | Forecast AQI > 300 (Very Poor or worse). No probability percentages. |
| Training rules | Chronological split only: train Jan–Sep 2024, Oct–Nov to stop training, **December 2024 test set never used for training or tuning**. A daily mean needs ≥ 18 valid hours (CPCB rule). Every score is compared with "tomorrow = today". |

More detail: [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md) · [`docs/PROJECT.md`](docs/PROJECT.md) ·
[`docs/EVALUATION.md`](docs/EVALUATION.md)

---

## Results

All numbers below are **measured against CPCB station data** (or IMD for weather), on December 2024,
a month the model never saw. Full history and every run: [`docs/LOG.md`](docs/LOG.md).

### 1. Lower error than "tomorrow = today" at 6 of 7 areas (small margin)

![Scorecard: our model vs persistence at 7 areas](outputs/presentation/slides/02_scorecard_7_areas.png)

| Area | Days scored | Our error (µg/m³) | "Tomorrow = today" | Right category (ours / baseline) | Very Poor alerts hit / false / missed |
|---|---|---|---|---|---|
| Delhi (Safdarjung) | 30 | **26.8** | 28.1 | 67% / 60% | 11 / 1 / 1 |
| Delhi (Palam) | 30 | **30.9** | 32.3 | 57% / 53% | 12 / 4 / 3 |
| Gurugram | 25 | **27.6** | 28.9 | 56% / 56% | 9 / 0 / 2 |
| Noida* | 13 | **42.2** | 45.6 | 54% / 38% | 5 / 1 / 1 |
| Ghaziabad | 30 | **22.3** | 22.5 | 47% / 50% | 3 / 2 / 2 |
| Faridabad | 21 | 20.1 | **19.5** | 52% / 57% | 3 / 1 / 0 |
| Greater Noida | 24 | **24.4** | 26.0 | 46% / 46% | 4 / 1 / 1 |

Average error **27.7 vs 29.0 µg/m³**; right category **54% vs 52%**. *Noida had only 13 days with
enough station data, so treat it with caution. Source: [`outputs/daily_aqi_scores.md`](outputs/daily_aqi_scores.md).

### 2. The replay: four evenings, four correct Very Poor warnings

![Safdarjung 17–20 Dec 2024: forecast vs actual](outputs/presentation/slides/01_replay_safdarjung_dec2024.png)

The model under-forecasts the peak, **missed the start** of the episode (16 Dec), and gave one false
alarm (28 Dec). The full month is replayable day by day at https://ritu-air-ncr.vercel.app/december.html:
pick a date, see each area's forecast, then press "Reveal" to compare it with what CPCB measured.

![December 2024 replay page: area cards, alert banner, forecast vs actual vs persistence chart](docs/images/website_december_replay.png)

### 3. The official IITM forecast is more accurate at city level

![IITM official forecast vs our model vs persistence](outputs/presentation/slides/03_vs_iitm_official_forecast.png)

From CPCB's daily Delhi-NCR bulletins (December 2024, 30 days): IITM gets the right city category
67% of the time, us 43%, "tomorrow = today" 40%. *Approximate comparison:* we forecast PM2.5 at
2 stations, while the city AQI uses all pollutants across ~38 stations. A perfect forecast of our
target would also score only 67%.

### 4. Supporting evidence: local correction fixes a big weather-model error

![GFS night-temperature error before and after correction](outputs/presentation/slides/04_gfs_correction_vs_imd.png)

Against IMD measurements at Safdarjung, our correction cuts the US GFS model's winter-night
temperature error from **7.39 °C to 1.97 °C**. Daytime maximum got worse (1.42 → 3.12 °C) and isn't
fixed yet. (The AQI model uses ECMWF, not GFS.)

---

## What's in this repository

| Path | What it is |
|---|---|
| [`src/`](src/) | Data fetchers ([CPCB](src/fetch_cpcb.py), [Open-Meteo/ECMWF](src/fetch_openmeteo.py), [boundary layer](src/fetch_blh.py), [CAMS](src/fetch_airquality.py), [IMD](src/fetch_imd.py)), the [AQI trainer + December scoring](src/train_daily_aqi.py), the [live forecaster](src/predict_live.py), weather scoring, and chart scripts |
| [`web/`](web/) | Static website on Vercel: [live page](web/index.html) + [live.js](web/live.js), [December replay](web/december.html) + [app.js](web/app.js), the [JSON feed](web/api/forecast.json), [headers](web/vercel.json) |
| [`android/`](android/) | Android app "Ritu Air" (Kotlin, Jetpack Compose, Glance widget, WorkManager, DataStore), with unit tests |
| [`outputs/`](outputs/) | Generated scores (CSV/MD), [per-day December predictions](outputs/daily_aqi_predictions_dec2024.csv), [alerts](outputs/daily_aqi_alerts_dec2024.csv), charts |
| [`training/`](training/) | Weather-correction (MOS) training system: job queue for two laptops, dashboard |
| [`tests/`](tests/) | [Leakage test](tests/test_no_leakage.py) (no feature may use future data), sharding test |
| [`configs/`](configs/) | The 7 forecast points ([`delhi_ncr.yaml`](configs/delhi_ncr.yaml)) and training settings |
| [`docs/`](docs/) | Project docs, see below |
| [`DATA_SOURCES.md`](DATA_SOURCES.md) | Every data source, its licence, and which CPCB station maps to which area |

**Docs worth reading**

- [`docs/PROJECT.md`](docs/PROJECT.md): plain-language overview
- [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md): data and training, technical and plain versions
- [`docs/PRODUCT_AND_USERS.md`](docs/PRODUCT_AND_USERS.md): who it's for and what decisions it changes
- [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md): the exact JSON feed format (`version: 1`)
- [`docs/LOG.md`](docs/LOG.md): dated record of every result, decision and mistake
- [`docs/PRESENTATION_BRIEF.md`](docs/PRESENTATION_BRIEF.md): numbers and claim rules for the pitch
- [`docs/EVALUATION.md`](docs/EVALUATION.md): metrics, splits and gates

---

## Run it yourself

Python 3.12+ (tested on 3.14).

```bash
pip install -r requirements.txt
```

**Reproduce the December 2024 AQI results** (needs the CPCB station files; see "Data" below):

```bash
python src/fetch_openmeteo.py --start 2024-01-01 --end 2024-12-31   # ECMWF/GFS forecasts + ERA5
python src/fetch_blh.py                                              # boundary-layer height
python src/train_daily_aqi.py          # writes outputs/daily_aqi_scores.md, predictions, alerts, error chart
python web/scripts/export_data.py      # refreshes the December replay page's data
pytest tests/                          # leakage + sharding tests
```

**Make a fresh live forecast and publish it:**

```bash
export OPENAQ_API_KEY=...              # free key from openaq.org (never commit it)
python src/predict_live.py             # writes web/api/forecast.json
cd web && vercel --prod                # deploys website + feed
```

**Build the Android app:** see [`android/README.md`](android/README.md). The short version is
`cd android && ./gradlew assembleDebug`, then `adb install -r app/build/outputs/apk/debug/app-debug.apk`.

### Data

All sources are free. Details and licences: [`DATA_SOURCES.md`](DATA_SOURCES.md).

- **CPCB CAAQMS stations:** measured PM2.5, used as truth. The 2024 hourly files were downloaded by hand
  from CPCB's data repository (the automated endpoint returned 404); live data comes via **OpenAQ v3**.
  Downloaded data isn't committed (`data/` is gitignored).
- **ECMWF and GFS forecasts, ERA5, boundary-layer height:** via Open-Meteo (CC BY 4.0, free tier is
  non-commercial).
- **IMD:** gridded daily temperature (weather results).
- **CPCB daily bulletins:** IITM's official forecast, for the benchmark.

---

## Limits and next steps

**Limits:**
- Only a small gain over "tomorrow = today", and it doesn't predict the *start* of smog episodes.
- One year of training data.
- AQI from PM2.5 only.
- The official forecast is better at city level.
- The live feed is updated by hand.
- CPCB data reaches OpenAQ in batches, so "next 24 h" starts at the station's last reading
  (shown as "data until").

**Next:**
1. Forecast the official AQI (add PM10, city average).
2. Use IITM/CAMS forecasts as an input and correct them per area.
3. Add tomorrow's mixing height, stubble-fire data (NASA FIRMS) and upwind stations.
4. Train on more winters.
5. Automate the daily runs, and add WhatsApp alerts and Hindi.

## Licence

Code licence: to be decided by the project owner. Data licences are per source; see
[`DATA_SOURCES.md`](DATA_SOURCES.md). Weather data by Open-Meteo.com (CC BY 4.0), Copernicus/ECMWF,
NOAA; air-quality data from CPCB (via data repository and OpenAQ); IMD.
