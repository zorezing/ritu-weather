# How the data and training work

Every section below is explained twice: **technical** (the real
terms, with actual values from this project) and **plain** (the
same thing in everyday words).

---

## 1. What data goes in

**Technical.** For each of 7 NCR points (Safdarjung is the
headline), we download hourly 2024 data from Open-Meteo:

- *Past forecasts* ("Previous Runs"): what GFS (`gfs_seamless`)
  and ECMWF (`ecmwf_ifs025`) predicted for each hour, at +24 h
  and +48 h lead time. Variables: `temperature_2m`,
  `dew_point_2m`, `relative_humidity_2m`, `wind_speed_10m`,
  `wind_direction_10m`, `precipitation`.
- *Stand-in truth*: ERA5 reanalysis (same variables) and CAMS
  PM2.5/PM10. Real truth (IMD daily gridded temperature/rain,
  CPCB pollution) is used wherever available.
- One full year = 8,784 hourly rows per file.

**Plain.** Think of it as collecting two diaries for the whole of
2024: what the big weather computers *said* would happen in
Delhi, and what *actually* happened. Training = comparing the
two diaries to learn each model's habits and mistakes.

## 2. What the model is trained on (parameters)

**Technical.** The MOS model is LightGBM (gradient-boosted
trees). For each job — one point × one target variable × one
lead time × one global model — inputs are:

- the global model's forecast values for that hour (all six
  variables above, not just the target),
- calendar features: hour of day, day of year (as sine/cosine so
  the model knows Dec 31 is next to Jan 1),
- static features: latitude, longitude, elevation.

The target is the **residual**: `truth − raw forecast`. The model
learns the *correction*, not the weather itself. Settings
(`configs/train_low_vram.yaml`): up to 2,000 trees,
learning rate 0.05, 63 leaves per tree, early stopping after 100
rounds without improvement. Data split is chronological:
train Jan–Sep 2024, validate Oct–Nov, test Dec 2024.

The PM2.5 model uses ECMWF weather forecasts + yesterday's PM2.5
(lag-24h and 24-hour mean) + calendar, and learns the residual
over *persistence* (tomorrow = today).

**Plain.** We don't teach the model weather from scratch — the
big models already did that. We teach it one small thing: "how
wrong is GFS usually, for this place, at this time of day, in
this season?" Like a friend who learns that your watch is always
10 minutes fast and mentally corrects it. The model looks at
what GFS predicted, the time of day, and the season, and outputs
the correction to apply.

## 3. Why residual training matters (a real lesson from this project)

**Technical.** Training on absolute values failed: ECMWF dewpoint
forecasts are missing for Jan–Feb 2024, so an absolute model
learned a broken mapping and scored MAE 4.18 °C in December vs
1.06 for the raw model. Residual training fixed it (GFS dewpoint
at Palam: 9.78 → 1.94 °C) because "predict zero correction" is a
safe fallback when data is missing.

**Plain.** If you teach "predict the temperature", missing data
teaches nonsense. If you teach "predict the *correction*", the
worst case is "no correction" — which is just the original
forecast. Safe by design.

## 4. How the scores are measured

**Technical.** MAE (mean absolute error) on the December 2024
test set, always shown next to two baselines: the raw global
model and persistence. Current bare-minimum results (vs ERA5
stand-in truth, +24 h, Safdarjung):

| target | raw MAE | after MOS |
|---|---|---|
| GFS temperature | 3.77 °C | 2.10 °C |
| GFS dewpoint | 9.53 °C | 2.12 °C |
| ECMWF temperature | 0.67 °C | 0.63 °C |
| ECMWF dewpoint | 0.79 °C | 0.84 °C |
| PM2.5 (vs CAMS) | 33.8 (persistence) | 32.5 µg/m³ |

Phase 0 context: raw GFS has a +4.3 °C warm bias at Safdarjung
(+6.1 °C on daily minimum temperature vs IMD); ECMWF is nearly
unbiased; persistence beats both raw models on IMD daily
max/min temperature.

**Plain.** We grade December forecasts the model never saw
during training, and we always show the "before" score next to
the "after" score. The honest picture: GFS needs a lot of
correction and we deliver it; ECMWF is already so good that our
correction barely helps (and once slightly hurt). We publish
both — that's the point of a scorecard.

## 5. How it changes with more training data

**Technical.** The learning-curve experiment retrains the same
jobs with train cutoffs Apr/Jun/Aug/Oct 2024 (train sizes
~1,700 → ~6,100 rows for GFS; ECMWF has fewer usable rows
because of the missing Jan–Feb dewpoint), test set fixed.
Results (`outputs/learning_curve.csv`):

- GFS temperature MAE: 3.32 → 2.97 → 1.67 → 2.10 °C — more data
  helps a lot, then saturates.
- ECMWF temperature/dewpoint: flat at ~0.6–0.8 °C at every size.
- PM2.5: flat/noisy (32–38 µg/m³) — one year of data is not
  enough to learn Delhi's pollution seasons yet.

**Plain.** Like studying: going from 3 months of examples to 9
months makes the GFS correction much smarter. But for ECMWF,
which is already accurate, extra studying changes almost
nothing. And pollution needs more than one year of examples
before patterns stick. The graph in `outputs/learning_curve.png`
shows exactly this, and every future run extends the record.

## 6. How this is achievable on two laptops

**Technical.** MOS jobs are tiny: 1–4 seconds each on CPU, no
GPU. 112 MOS jobs + 7 pollution jobs are sharded across the two
laptops by a git-synced job queue (atomic claim files, no
distributed training). The only GPU work is the optional future
ConvGRU, sized for 6 GB VRAM (fp16 mixed precision, batch 8 ×
grad-accum 2, ~2 GB used) — and it only happens if it beats MOS
by ≥5% on the same test (Gate 3). Data volumes are megabytes,
not terabytes; the Phase 2 ERA5 map dataset is the one heavy
download (hours), and it is gated too.

**Plain.** Correcting a forecast is a small job — like learning
one person's habits, not simulating the planet. A normal laptop
does it in seconds. The expensive supercomputer work was already
done by GFS/ECMWF; we just download their answers and learn
Delhi's local corrections on top.

## 7. How it's better than existing apps

**Technical.** (1) *Local bias correction* verified per point
against IMD/CPCB, with a published scorecard — existing apps
show raw global output with no local verification. (2) *Impact
variables* the apps don't provide for NCR: PM2.5/AQI vs CPCB,
fog risk (from corrected dewpoint spread), heat index /
wet-bulb, ventilation index. (3) *Delivery*: decision-ready
push (WhatsApp planned) instead of pull-based charts. Honest
limits: we do not beat ECMWF's raw temperature by much; gains
are largest where the raw model is biased (GFS, night-time
minima, dewpoint/fog) and for pollution.

**Plain.** Google tells Delhi the weather; we tell Delhi what
to do about it — and we show our homework. "Fog likely till
9 am, AQI severe tomorrow, heat stress high by noon" is more
useful than a temperature number, especially when it's checked
against Delhi's own measuring stations.

## 8. Known limits (so nobody over-claims)

- One year of training data (2024) — rare events (extreme fog
  spells, record heat) are under-represented.
- Scores vs ERA5/CAMS are provisional until IMD hourly + CPCB
  measured truth are fully in place (Gate 0).
- Open-Meteo's free tier is non-commercial; a public/paid
  service needs a licence decision first.
- The GFS warm bias is measured in Open-Meteo's served data;
  whether it is GFS itself or the serving layer is not yet
  established — we report it as observed.
