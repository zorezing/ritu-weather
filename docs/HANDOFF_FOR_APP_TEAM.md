# Handoff: context for the application team

This document gives a new team member (and their AI assistant)
the full context of the ritu-weather project: what it is, what
exists today, how the pieces fit, and what the application side
needs to build. The data contract is in `API_CONTRACT.md`.

## 1. What the project is

ritu-weather is a locally bias-corrected weather + air-quality
forecasting system for 7 points in Delhi NCR: Safdarjung
(headline), Palam, Gurugram, Noida, Ghaziabad, Faridabad,
Greater Noida.

Core idea: global weather models (GFS, ECMWF) have measurable
local biases over Delhi (GFS runs ~+4.3 °C too warm at
Safdarjung, dewpoint ~6 °C too dry). We train small
LightGBM "MOS" correction models on 2024 forecast-vs-actual
pairs to remove those biases per point, and derive decision
products (fog risk, heat stress, PM2.5/AQI) on top. Every
score is verified against IMD/CPCB ground truth and published
— the scorecard is a core product feature, not an internal
metric.

The team split:
- **Model + website/API side** (existing): data fetching,
  training, scoring, and serving forecast data over HTTP.
- **Application side** (new): mobile app + home-screen widgets
  (+ later WhatsApp delivery) that consume the API.

## 2. How the model side works (summary)

Full detail in `HOW_IT_WORKS.md`. In brief:

- Inputs: Open-Meteo Previous Runs (GFS `gfs_seamless`, ECMWF
  `ecmwf_ifs025` past forecasts at +24 h/+48 h), truth from
  IMD gridded daily (via imdlib) + ERA5/CAMS interim stand-ins
  (CPCB measured PM2.5 pending — downloader ready, site
  unreachable from our server).
- Model: LightGBM gradient-boosted trees, one small model per
  point × variable × lead × global model. Target is the
  *residual* (truth − raw forecast). ~15 inputs (6 forecast
  variables, hour/season features, lat/lon/elevation). Biggest
  trained model: 423 trees (~50k parameters), trains in
  seconds on CPU. This is classic ML post-processing (MOS),
  NOT fine-tuning of GFS/ECMWF (they are physics models).
- Splits are chronological: train Jan–Sep 2024, validate
  Oct–Nov, test Dec 2024. Never random splits.
- Training is sharded across two RTX 4050 laptops via a
  git-synced job queue (`training/` package). Current scope
  is deliberately **bare-minimum**: 5 jobs (Safdarjung
  temperature + dewpoint, +24 h, both models, + PM2.5).
  Do not run the full 112-job sweep without explicit approval.
- A future ConvGRU neural network is gated: only built if it
  beats MOS by ≥5% on the same test.

Key measured results (Dec 2024 test):
- vs ERA5 (interim): GFS temp MAE 3.77→2.10 °C, GFS dewpoint
  9.53→2.12 °C, ECMWF temp 0.67→0.63, ECMWF dewpoint
  0.79→0.84 (slightly worse — ECMWF already near-unbiased).
- vs IMD gridded daily: Tmin fix holds (GFS 7.39→1.97);
  Tmax MOS hurts (GFS 1.42→3.12) because models trained on
  ERA5 inherit ERA5-vs-IMD offsets; persistence still best
  (1.15/1.00). Lesson: headline claims need IMD-trained
  models. ERA5/CAMS scores are provisional and must be
  labelled as such in any UI.
- PM2.5 (vs CAMS interim): 32.5 vs persistence 33.8 µg/m³ —
  marginal; plumbing proof only.

## 3. What the application must do

- Show per-point corrected forecasts (+24 h/+48 h):
  temperature, dewpoint/humidity, wind, rain.
- Show decision products: fog risk, heat stress, PM2.5/AQI
  per area.
- Show the scorecard (raw vs corrected accuracy vs IMD/CPCB)
  — transparency is the differentiator; do not hide bad scores.
- Home-screen widgets (Android + iOS) with the same data,
  refreshed from the API with local caching.
- Later: WhatsApp alerts (Business API), Hindi voice notes.

Design principles for the app:
- Plain language first ("fog likely till 9 am"), numbers second.
- Per-area, never one "Delhi" number.
- Always show data freshness and truth source when showing
  accuracy claims.

## 4. Recommended architecture (proposal — confirm before building)

1. **One JSON REST API is the single source of truth.**
   The website/backend computes and serves forecasts; the app
   and widgets are thin clients that only render API data.
   This keeps model logic in one place and lets us fix
   forecasts server-side without app updates.
2. **Versioned endpoints** (`/v1/...`) per `API_CONTRACT.md`.
   Additive changes only within a version.
3. **Widgets fetch the same API** on a schedule (e.g. hourly),
   cache the last response, and render offline from cache.
   No separate widget backend.
4. **WhatsApp later reuses the same API** — a small notifier
   service reads `/v1/forecast/{point}` and formats messages.
5. **Scorecard endpoint** (`/v1/scorecard`) serves the
   published verification numbers so app and website always
   agree.

Alternatives considered: app computing corrections on-device
(rejected — model updates would need app releases, and truth
data isn't on the phone); GraphQL (rejected for now — REST is
simpler for a small team and widget fetchers).

## 5. Repo map (zorezing/ritu-weather)

- `docs/PROJECT.md` — plain-language project overview
- `docs/HOW_IT_WORKS.md` — data/training, technical + plain
- `docs/PRODUCT_AND_USERS.md` — product, users, need, limits
- `docs/WORKFLOW.md` — pipeline flowchart (Mermaid + PNG)
- `docs/QUICKSTART_TRAINING.md` — laptop training steps
- `docs/API_CONTRACT.md` — the data contract for the app
- `src/` — fetchers (`fetch_openmeteo.py`,
  `fetch_airquality.py`, `fetch_imd.py`, `fetch_cpcb.py`),
  scoring (`evaluate.py`, `score_imd_daily.py`,
  `score_mos_minimal_imd.py`), graphs
  (`presentation_graphs.py`, `flowchart.py`)
- `training/` — job queue, MOS/pollution trainers, launcher,
  dashboard (port 8765), learning-curve recorder
- `outputs/` — scorecards, learning curve CSV/MD, graphs
- `configs/delhi_ncr.yaml` — the 7 points; 
  `configs/train_low_vram.yaml` — training settings

## 6. Open decisions (do not assume)

- Commercial vs non-commercial: Open-Meteo free tier is
  non-commercial only; public launch needs paid licences +
  WhatsApp Business costs. Blocks public release.
- First audience: households vs a niche (schools/sites).
- CPCB measured data + IMD hourly access (Gate 0) — needed
  before public accuracy claims.
- App platform order (Android first?) and widget scope.

## 7. Working rules

- Bare-minimum training scope unless explicitly approved.
- ERA5/CAMS = interim stand-ins; never present as measured
  truth. IMD/CPCB = headline truth.
- Chronological splits only; December test is sacred.
- Publish bad scores too — the scorecard is the product.
- Explain things in both technical and plain language.
