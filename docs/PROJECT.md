# ritu-weather — what this project is

A plain-language guide to the project: what we're building, why,
how it works, and where things stand. (Technical details live in
`PLAN_v2.md`, `DATA_SOURCES.md`, and `EVALUATION.md`.)

## The one-paragraph version

ritu-weather is a weather + air-pollution forecasting system for
Delhi NCR (Delhi, Gurugram, Noida, Ghaziabad, Faridabad, Greater
Noida). Big global weather models already forecast Delhi, but they
have local biases — for example, the GFS model runs about 4 °C too
warm for Delhi. We train small correction models on Delhi's own
past data to fix those biases, and we add forecasts the big apps
don't give well: PM2.5 / AQI, fog risk, and heat stress. Every
claim we make is checked against real measurements from IMD
(weather) and CPCB (pollution), and the scorecard is published so
anyone can verify it.

## Why not just use Google Weather / existing apps?

- **They show the raw global model.** Nobody corrects it for
  Delhi specifically, and nobody shows you how accurate it
  actually was at your location.
- **They don't do Delhi's real problems well:** winter fog,
  PM2.5/AQI spikes, heat-wave stress. Those decide school
  closures, morning runs, construction work, asthma risk.
- **Our edge:** local correction verified against IMD/CPCB, plus
  decision-ready delivery (the plan includes WhatsApp alerts —
  "tomorrow: fog likely till 9 am, AQI severe, keep kids indoors"
  instead of just "18 °C, hazy").

We will not beat Google at raw global forecasting. We win on
local accuracy for Delhi, pollution, and usefulness.

## The key ideas, in plain words

**Global weather models (GFS, ECMWF).** Supercomputer simulations
of the whole atmosphere, run by the US (GFS) and Europe (ECMWF).
Free to use via Open-Meteo. Good overall, but biased in specific
places — that's the gap we fill.

**MOS (Model Output Statistics).** A small machine-learning model
that learns "when GFS says X for Safdarjung in winter at night,
reality is usually X − 5". It corrects the global model's output
using local history. Cheap to train (seconds on a laptop CPU),
and it's our main product for now.

**Truth.** To train and grade, we need to know what actually
happened. Real truth = IMD weather measurements and CPCB
pollution measurements. We also use two *stand-ins* while real
data is being arranged: ERA5 (a reconstructed weather history)
and CAMS (a modelled pollution history). Stand-ins are fine for
building and testing the plumbing, but final scores must be
against IMD/CPCB. We always label which one a score used.

**Train / test split.** The model learns from Jan–Sep 2024,
practices on Oct–Nov, and is graded on Dec 2024 — data it has
never seen. Grading on unseen data is the only honest score.

**MAE (mean absolute error).** Average size of the mistake.
"Temperature MAE 2.1 °C" means forecasts are off by about 2 °C
on average. Lower is better.

**Learning curve.** We retrain with more and more data and record
the test score each time, so we can see (and graph) whether more
data actually helps, and by how much. Recorded in
`outputs/learning_curve.csv`.

**ConvGRU (later, only if it earns it).** A bigger neural network
that learns from weather *maps* instead of single points. It only
gets built if it beats the MOS baseline by a pre-agreed margin
(≥5% on temperature) on the same test. No margin, no ConvGRU.

**Gates.** Checkpoints with pass/fail rules decided in advance:
Gate 0 = real truth data secured; Gate 3 = ConvGRU must beat MOS
by the margin. Gates stop us from fooling ourselves.

## What we're building, piece by piece

1. **Data fetchers** (`src/`) — download 2024 history: GFS/ECMWF
   past forecasts, ERA5, CAMS pollution, IMD measurements.
2. **Correction models** (`training/`) — LightGBM MOS for
   temperature, dewpoint (→ humidity/fog), and a PM2.5 model.
   Jobs are split across the two laptops automatically via git.
3. **Scoring** (`src/evaluate.py`, `outputs/`) — every model
   graded against truth, compared with the raw model and with
   "persistence" (assuming tomorrow = today).
4. **Learning-curve recorder** (`training/learning_curve.py`) —
   test scores as training data grows, with graphs.
5. **Dashboard** (`training/dashboard.py`) — a local web page
   showing training progress and results live.
6. **Later:** fog-risk and heat-stress products, WhatsApp
   delivery, and possibly the ConvGRU map model.

## Where things stand (2026-11-30)

- **Phase 0 done:** raw GFS/ECMWF graded for all 7 NCR points.
  Headline finding: GFS is ~4 °C too warm for Delhi; ECMWF is
  already good (MAE 0.8 °C); simple persistence beats both on
  daily max/min temperature vs IMD.
- **First models trained (bare minimum):** MOS cuts GFS
  temperature error from 3.77 → 2.10 °C and dewpoint error from
  9.53 → 2.12 °C. PM2.5 model slightly beats persistence
  (32.5 vs 33.8 µg/m³, vs CAMS stand-in truth).
- **Learning curve recorded:** more training data clearly helps
  GFS corrections; ECMWF barely changes (already good).
- **Open item:** real CPCB pollution measurements — the CPCB
  site is unreachable from our server; to be retried from a
  laptop on an Indian network.

## What's next

1. Run the bare-minimum training + learning curve on the two
   laptops (see `QUICKSTART_TRAINING.md`).
2. Get CPCB measured data; re-grade pollution against it.
3. Decide the open questions: commercial vs non-commercial
   (affects data licences and any public WhatsApp service),
   and who the first users are.
4. Only then consider the ConvGRU map model (Phase 2 data prep
   is the long pole).

## Glossary

- **NCR** — National Capital Region (Delhi + surrounding cities).
- **Safdarjung / Palam** — Delhi's two main weather stations;
  Safdarjung is our headline point.
- **Dewpoint** — temperature at which air saturates; close to air
  temperature ⇒ fog likely.
- **PM2.5** — fine dust particles; the main driver of Delhi AQI.
- **AQI** — Air Quality Index, the public 0–500 pollution scale.
- **Persistence** — the naive forecast "tomorrow = today"; any
  real model must beat it.
- **Interim truth** — a stand-in dataset (ERA5/CAMS) used until
  measured truth (IMD/CPCB) is in place. Scores against it are
  provisional.
