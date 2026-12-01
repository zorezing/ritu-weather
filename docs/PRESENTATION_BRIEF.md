# Ritu Weather — Presentation Brief (for the AI building the slides)

**Read this whole file before making any slide.** It is the single source of truth for what the
project is, how it works, what the results are, and what may and may not be claimed. Every number
below is measured; do not round differently, invent new numbers, or add claims that are not here.

Last updated: 1 December 2026 (hackathon demo day).

---

## 1. One-paragraph summary

**Ritu Weather** forecasts **tomorrow's air quality (AQI) for 7 areas of Delhi NCR** and turns it into a
plain-language alert the evening before a bad-air day, shown on a website and an Android home-screen
widget. A small machine-learning model (LightGBM) combines the weather forecast (wind, humidity,
how high the air is mixing) with today's real pollution reading from each area's nearest CPCB station.
Every forecast is checked against what CPCB actually measured, and the results — including where we
lose — are published openly.

**Tagline:** *Tomorrow's air, for your area, the evening before — with an honest record of how right we were.*

---

## 2. The hackathon problem statement (MoES, shortlisted)

**Air Pollution and Weather Forecasting, Delhi NCR (Ministry of Earth Sciences)**

- Real-world problem: better short-term air quality forecasts are needed from weather and past readings.
- Required features:
  1. Next-day AQI/PM2.5 forecaster with weather features
  2. Error chart
  3. Alert when the forecast crosses a threshold

**All three are built and working.** Make this explicit on a slide (a 3-item checklist with ticks).

---

## 3. The 7 areas

| Area | Nearest CPCB station used as truth |
|---|---|
| Delhi (Safdarjung) | IMD Lodhi Road, Delhi - IITM (site_109), 2.1 km |
| Delhi (Palam) | IGI Airport (T3), Delhi - IITM (site_106) |
| Gurugram | Vikas Sadan, Gurugram - HSPCB (site_146) |
| Noida | Sector-116, Noida - UPPCB (site_5122) |
| Ghaziabad | Sanjay Nagar, Ghaziabad - UPPCB (site_5081) |
| Faridabad | New Industrial Town, Faridabad - HSPCB (site_5340) |
| Greater Noida | Knowledge Park-III, Greater Noida - UPPCB (site_1541) |

Safdarjung is an IMD *weather* station, not a pollution monitor, which is why it maps to Lodhi Road.

---

## 4. How it works

### Plain-language version (use on slides)
Pollution sources in Delhi don't change much day to day; **the weather decides whether smoke clears or
gets trapped.** On cold, still winter nights the air acts like a lid (a low "mixing height") and smog builds up.
So for each area we take:

1. **Tomorrow's weather forecast** (ECMWF, the European weather model): wind, temperature, humidity, rain
2. **How high the air has been mixing** and the ventilation (wind × mixing height)
3. **Today's real PM2.5** at that area's CPCB station

→ the model forecasts tomorrow's average PM2.5 → converts it to the official **CPCB AQI** and category →
**alert if AQI > 300 (Very Poor)** → next day, **checked against CPCB**.

### Flow (draw this as a diagram)
```
[Weather forecast (ECMWF)]   [Today's CPCB PM2.5]   [Delhi's history (2024)]
              \                       |                       /
               ---------->  Forecast model (LightGBM)  <------
                                       |
                           Tomorrow's AQI, 7 areas
                              /                \
            Alert the evening before        Error chart
            (only if AQI > 300)             (next day: forecast vs what happened)
                                                 |
                                       errors guide retraining
```

### Delivery
- **One JSON feed** (`https://ritu-air-ncr.vercel.app/api/forecast.json`) feeds both the **website** and the
  **Android widget**, so they always agree. "One feed, every screen."
- Website: https://ritu-air-ncr.vercel.app (live forecast, 7 area cards, alerts)
- December 2024 replay + error chart: https://ritu-air-ncr.vercel.app/december.html
- Android app "Ritu Air" with a home-screen widget showing the next-24 h AQI, category, colour bar and advice.

---

## 5. Technical details (for a "How it's built" slide and speaker notes)

| Item | Detail |
|---|---|
| Model | LightGBM (gradient-boosted decision trees), **one model per area** |
| Target | Next-day 24 h mean PM2.5, predicted as a *change from today* (residual over persistence) |
| Size | 4–45 small trees per area (Safdarjung 16); a few thousand learned values; **tens of kilobytes**; trains in seconds on a laptop CPU, no GPU |
| Inputs (~15) | Today's PM2.5 + 24 h mean; ECMWF forecast temperature, dewpoint, humidity, wind speed/direction, rain; previous-day boundary layer height, wind, ventilation index; day-of-year and day-of-week |
| Output | PM2.5 → CPCB AQI (PM2.5 sub-index) → category (Good / Satisfactory / Moderate / Poor / Very Poor / Severe) |
| Alert | Forecast AQI > 300 (Very Poor). **No probability percentages are shown.** |
| Training | 2024 CPCB data (plus 2023 for Safdarjung), Jan–Nov; **December 2024 never seen in training** |
| Testing rules | Chronological split only; automatic "no future data" (leakage) test; ≥18 valid hours per daily mean (CPCB rule); every score compared with "tomorrow = today" |
| Data sources (all free) | CPCB CAAQMS stations (manual download 2024; live via OpenAQ), ECMWF + boundary layer via Open-Meteo, IMD gridded temperature (weather results) |
| Stack | Python, LightGBM, pandas; static site on Vercel; Android app in Kotlin (Jetpack Glance widget) |

**Why LightGBM, not deep learning / an LLM:** one year of data; tree models work well on small tabular
data, train in seconds, run free, and show which inputs mattered. If compared to "7B"-style AI models:
ours is roughly a million times smaller — on purpose.

---

## 6. Results (all measured — use exactly these numbers)

### 6a. AQI forecaster vs "tomorrow = today" — real CPCB data, December 2024
"Tomorrow = today" (persistence) is the standard simple baseline: guess tomorrow equals today.

| Area | Days scored | Our error (µg/m³) | "Tomorrow = today" | Right category (ours / baseline) | Very Poor alerts hit / false / missed |
|---|---|---|---|---|---|
| Delhi (Safdarjung) | 30 | 26.8 | 28.1 | 67% / 60% | 11 / 1 / 1 |
| Delhi (Palam) | 30 | 30.9 | 32.3 | 57% / 53% | 12 / 4 / 3 |
| Gurugram | 25 | 27.6 | 28.9 | 56% / 56% | 9 / 0 / 2 |
| Noida | 13 | 42.2 | 45.6 | 54% / 38% | 5 / 1 / 1 |
| Ghaziabad | 30 | 22.3 | 22.5 | 47% / 50% | 3 / 2 / 2 |
| Faridabad | 21 | 20.1 | 19.5 | 52% / 57% | 3 / 1 / 0 |
| Greater Noida | 24 | 24.4 | 26.0 | 46% / 46% | 4 / 1 / 1 |

- **Average error 27.7 vs 29.0 µg/m³; right category 54% vs 52%.**
- **Beats the baseline at 6 of 7 areas** (Faridabad slightly worse). The margin is **small**.
- Noida had only 13 scorable days — treat with caution.

### 6b. The replay story (headline demo moment) — Safdarjung, CPCB measured
| Forecast for | Our forecast (made the evening before) | Actual | Category |
|---|---|---|---|
| 17 Dec 2024 | 335 | 377 | Very Poor / Very Poor |
| 18 Dec 2024 | 368 | 401 | Very Poor / Very Poor |
| 19 Dec 2024 | 379 | 389 | Very Poor / Very Poor |
| 20 Dec 2024 | 367 | 387 | Very Poor / Very Poor |

"Four evenings, four correct Very Poor warnings." Honest notes: it under-forecasts the peak; it missed the
**start** of the episode (16 Dec) and gave a false alarm on 28 Dec (forecast 319, actual 107).

### 6c. Benchmark vs the official IITM forecast (approximate)
Source: CPCB daily Delhi-NCR bulletins, December 2024 (IITM's next-day category vs actual Delhi city AQI), 30 days.

| Method | Right category | Within one category | Severe days caught (of 6) | Very Poor+ alerts hit/false/missed |
|---|---|---|---|---|
| **IITM official** | **67%** | 97% | **5** | 11 / 2 / 2 |
| Our model | 43% | 93% | 1 | 11 / 1 / 2 |
| "Tomorrow = today" | 40% | 93% | 4 | 11 / 2 / 2 |

**IITM is more accurate.** Caveat (must appear on the slide in small text): we forecast PM2.5 at 2 stations;
the city AQI uses all pollutants across ~38 stations; a perfect forecast of our target would also score 67%.

### 6d. Weather correction (supporting evidence that local correction works)
Against IMD measurements, Safdarjung, December 2024:

| | Raw GFS (US model) | After our correction |
|---|---|---|
| Night minimum temperature error | 7.39 °C | **1.97 °C** |
| Daytime maximum temperature error | 1.42 °C | 3.12 °C (worse — not fixed yet) |

Also (vs ERA5 stand-in data): GFS temperature 3.77 → 2.10 °C, dewpoint 9.53 → 2.12 °C.
**GFS does not forecast air quality**; the AQI model uses ECMWF, not GFS.

---

## 7. Positioning — what we contribute (and what we don't)

**We do NOT claim:** a new algorithm, beating IITM, or high "accuracy". MOS / ML bias correction is well
established (IMD, NCMRWF, IITM, published research).

**We DO contribute — "the last mile":**
1. **Per-area forecasts** — the public usually gets one category for all of Delhi (e.g. CPCB's bulletin).
2. **Plain-language alerts on phones, the evening before** — the official forecast is built for authorities (GRAP).
3. **An open scorecard** — tested against real CPCB data, the simple baseline *and* the official forecast, including where we lose.
4. **Cheap and open** — free data, runs on a laptop, any city with CPCB stations can be added.

**Context:** CEEW found Delhi's official Early Warning System under-predicts PM2.5 concentrations by
30–35% and recommended machine-learning bias correction — exactly the layer we're building toward.

**Vision / ask:** pilot Ritu Weather as a **public delivery layer on top of MoES's existing forecasts**:
take IITM's forecast as an input, correct it per area against CPCB, deliver it to phones.

---

## 8. Users (one slide, could be icons)

| User | Decision tomorrow's AQI changes | What they get |
|---|---|---|
| Parents / households | Kids play indoors, masks, windows shut | "Noida tomorrow: Very Poor, keep kids indoors" |
| Schools | Assembly, sports, outdoor activities | Next-day AQI per campus area |
| Asthma patients, elderly | Skip morning walk, carry inhaler | Alert when tomorrow crosses Very Poor |
| Runners / cyclists | Train indoors or shift timing | Area-level forecast on a widget |
| Construction sites | Dust control, GRAP restrictions | Per-site AQI |
| RWAs / housing societies | Postpone events, resident notices | Shareable daily alert |
| Authorities | GRAP decisions | Per-area forecasts + public error record |

---

## 9. Limits and next steps (one honest slide)

**Limits:** small gain over "tomorrow = today"; doesn't predict the *start* of smog episodes; one year of data;
PM2.5-only AQI; official forecast more accurate at city level; live forecast updated manually.

**Next steps:**
1. Forecast the official AQI (add PM10, city-level average)
2. Use IITM/CAMS forecast as an input and correct it locally
3. Inputs that drive sudden changes: tomorrow's mixing height, stubble-fire data (NASA FIRMS), upwind stations
4. More winters of training data
5. Automated daily runs, WhatsApp alerts, Hindi + regional languages

---

## 10. Slide plan (~12 slides, 7 minutes + demo)

| # | Title (finding-style) | Content | Visual |
|---|---|---|---|
| 1 | Ritu Weather | Tagline, team names, MoES problem statement title | Widget screenshot on a phone |
| 2 | Delhi finds out about bad air once it's breathing it | Problem: today's AQI only, one number for the city | Simple icon row: parent, school, asthma patient |
| 3 | All three required features are built | ✓ Forecaster with weather features ✓ Error chart ✓ Threshold alert | Checklist |
| 4 | Live: tomorrow's AQI for 7 NCR areas | (Live demo — website + phone widget) | Website screenshot (backup) |
| 5 | Weather decides whether smog clears or gets trapped | Plain-language "how it works" | Flow diagram (section 4) |
| 6 | Small, fast, honest model | Technical table (condensed from section 5) | Table |
| 7 | Four evenings, four correct Very Poor warnings | Replay 17–20 Dec | `01_replay_safdarjung_dec2024.png` |
| 8 | Lower error than "tomorrow = today" at 6 of 7 areas | Scorecard | `02_scorecard_7_areas.png` (+ optionally `06_aqi_error_chart.png`) |
| 9 | The official IITM forecast is more accurate at city level | Honest benchmark + caveat | `03_vs_iitm_official_forecast.png` |
| 10 | Local correction works: GFS night error 7.4 → 2.0 °C | Weather evidence (optional slide) | `04_gfs_correction_vs_imd.png` |
| 11 | We add the last mile | 4 contributions + users | Icons / short list |
| 12 | Next: build on the official forecast | Next steps + the pilot ask | Roadmap (3–5 steps) |

Optional backup slides (after "Thank you"): full results table, data sources, glossary, live-feed JSON sample.

**Image files** (in the repo at `outputs/presentation/slides/` and `outputs/presentation/`):
- `01_replay_safdarjung_dec2024.png`
- `02_scorecard_7_areas.png`
- `03_vs_iitm_official_forecast.png`
- `04_gfs_correction_vs_imd.png`
- `06_aqi_error_chart.png` (full-month line chart, Safdarjung, CPCB)
- Do **not** use `outputs/learning_curve.png` (outdated, pre-CPCB).

---

## 11. Design guidance

- **Slide titles state the finding**, not the topic ("Four evenings, four correct warnings", not "Results").
- One idea per slide; large numbers; minimal text (speaker carries the detail).
- **AQI colours = official CPCB categories** (use only for AQI categories):
  Good #00B050 · Satisfactory #92D050 · Moderate #FFD000 · Poor #FF9900 · Very Poor #FF0000 · Severe #C00000
- Brand/neutral colours for everything else: our model = blue #257DE0; comparison = orange #F47230 or grey #9C9C9C.
- Clean, light background; dark text. Charts are already 16:9 at 1600×900 — place them full-width.
- Source line in small text on every results slide ("Truth: CPCB measured, December 2024").

---

## 12. Claim rules — never break these

| Never say | Say instead |
|---|---|
| "More accurate than IITM / the government" | "IITM is more accurate at city level; we add the per-area last mile" |
| Any probability ("95% chance") | "Forecast: Very Poor" |
| "We invented a new method" | "We applied an established method (MOS) to the last mile" |
| "We use GFS to forecast AQI" | "Our AQI model uses the ECMWF weather forecast" |
| "IITM only gives one number for Delhi" | "What usually reaches the public is one category for Delhi" |
| "Real-time" | "Updated from the latest CPCB readings" |
| "Accuracy 54%" alone | "Right category 54% vs 52% for 'tomorrow = today'" |
| Numbers on CAMS or ERA5 as "accuracy" | Only CPCB- or IMD-measured numbers |

---

## 13. Glossary (for the AI, and for a backup slide)

- **AQI** — India's 0–500 air quality scale; categories as in section 11.
- **PM2.5** — fine particles ≤2.5 µm (smoke, exhaust); go deep into lungs; drive Delhi's winter AQI. **PM10** — up to 10 µm (dust).
- **CPCB** — Central Pollution Control Board; runs the monitoring stations (real measurements).
- **IMD** — India Meteorological Department (weather measurements). **IITM** — runs Delhi's Air Quality Early Warning System.
- **MoES** — Ministry of Earth Sciences (set this problem). **GRAP** — Delhi's staged anti-pollution rules.
- **GFS / ECMWF** — US / European global weather models.
- **MOS** — Model Output Statistics: learning a big model's local mistakes and correcting them.
- **Persistence / "tomorrow = today"** — simplest forecast; the baseline every model must beat.
- **Mixing height / boundary layer** — how high the air mixes; low = pollution trapped.
- **LightGBM** — fast ML method using many small decision trees.
- **MAE** — average size of the error.

---

## 14. Related material
- Word-for-word pitch script (7-min and 3-min versions) and delivery tips: "Pitch script" tab of the
  *Ritu Weather — Project Brief & Pitch Guide* doc.
- 46 likely judge questions with plain and technical answers: *Ritu Weather — Judge Q&A Prep* doc.
- Repo docs: `docs/LOG.md` (full history), `DATA_SOURCES.md`, `docs/API_CONTRACT.md`.
