# Project log

Chronological record of what was built, measured, decided, and
learned. Newest entries at the bottom. Numbers are measured
unless marked as estimates. Truth sources are always named:
IMD/CPCB = measured truth; ERA5/CAMS = interim stand-ins.

## 2026-11-30 — project start

- Reviewed the original generic India-wide plan; replaced with
  `docs/PLAN_v2.md`: 7 NCR points, MOS-first with ConvGRU
  gated (≥5% margin), IMD/CPCB as headline truth, fog/heat/
  AQI targets. Repo: `zorezing/ritu-weather` (public).
- **Phase 0 done:** fetched 2024 Open-Meteo Previous Runs
  (GFS + ECMWF, +24/+48 h) + ERA5 archive for all 7 points;
  IMD gridded daily truth via imdlib. Key findings (Safdarjung
  +24 h): GFS T2m bias +4.3 °C vs ERA5 (Tmin +6.1 °C vs IMD),
  ECMWF near-unbiased (MAE 0.81 °C); persistence beats both
  raw models on IMD daily Tmax/Tmin. GFS anomaly checked: not
  timezone/elevation; cause (GFS vs serving layer) unproven.
- CPCB PM2.5 download failed (site unreachable from server);
  retry pending from laptop network. OpenAQ needs API key.

## 2026-11-30 — training system

- Two-laptop (RTX 4050 ×2) training built: git-synced job
  queue, atomic claims, no DDP. 112 MOS + 4 ConvGRU + 7
  pollution jobs defined; **bare-minimum scope only** (user
  decision): 5 jobs — Safdarjung temp+dewpoint +24 h (GFS +
  ECMWF) + PM2.5.
- MOS must be residual (truth − raw): absolute-value MOS
  failed (ECMWF dewpoint MAE 4.18 vs raw 1.06) due to missing
  Jan–Feb 2024 ECMWF dewpoint. Residual fixed it.
- Minimal results (Dec 2024 vs ERA5 interim): GFS temp
  3.77→2.10, GFS dewpoint 9.53→2.12, ECMWF temp 0.67→0.63,
  ECMWF dewpoint 0.79→0.84 (slightly worse).
- Pollution added: CAMS PM2.5 fetched (interim); PM2.5 model
  MAE 32.5 vs persistence 33.8 µg/m³ (vs CAMS) — marginal.
- Laptop fetch hit SSL CERTIFICATE_VERIFY_FAILED (AV HTTPS
  inspection); fixed with `truststore` + retries + resume.
- Learning-curve recorder built: retrains minimal jobs with
  Apr/Jun/Aug/Oct cutoffs vs fixed Dec test; records to
  `runs/metrics/learning_curve.jsonl`, regenerates CSV/MD/PNG.
  First run: GFS temp 3.32→2.10 with more data; ECMWF flat;
  PM2.5 noisy.
- Dashboard (port 8765) auto-pulls git every 30 s.
- Launcher fix: stale claims (>15 min, no result) are taken
  over by the running laptop; launcher exits when all jobs
  done instead of waiting forever. Verified on VM.
- Laptop 1 ("king") ran minimal training + learning curve:
  numbers reproduce the VM run exactly.

## 2026-11-30 — docs & presentation

- `docs/PROJECT.md`, `docs/HOW_IT_WORKS.md`,
  `docs/PRODUCT_AND_USERS.md`, `docs/QUICKSTART_TRAINING.md`,
  `docs/WORKFLOW.md` + flowchart, 4 presentation graphs
  (3 measured + 1 labelled ESTIMATE projection).
- Competitor check: no existing app does the full combination
  (per-point correction + published IMD/CPCB scorecard +
  fog/heat/AQI products + WhatsApp/widgets). IITM EWS is
  air-quality-only, government/GRAP audience. MOS itself is
  not new (1970s); the difference is open local application
  + published scorecard.
- Team split: partner builds app/widgets; user continues
  model + website/API. Handoff docs pushed:
  `HANDOFF_FOR_APP_TEAM.md`, `API_CONTRACT.md` (v1 draft),
  `AGENTS.md`, `AI_GUIDE.md` (touch/don't-touch rules).

## 2026-11-30 — IMD scoring: the Tmax problem

- Bare-minimum MOS scored vs IMD gridded daily (Dec 2024,
  Safdarjung): Tmin fix holds (GFS 7.39→1.97, ECMWF
  2.51→1.94); **Tmax correction hurts** (GFS 1.42→3.12,
  ECMWF 1.55→1.70); persistence still best (1.15/1.00).
- Likely cause: ERA5-trained models inherit ERA5's ~−1.1 °C
  December Tmax offset vs IMD. ERA5 scores must not be
  quoted as Delhi skill.

## 2026-11-30 — persistence feature + IMD-direct daily models

- Added persistence feature (truth at valid_time − lead) to
  hourly MOS; retrained 4 jobs. Vs ERA5: mixed (GFS dewpoint
  2.12→1.95 better; GFS temp 2.10→2.30, ECMWF dewpoint
  0.84→1.05 worse). Vs IMD daily: Tmax NOT fixed (GFS 3.31,
  ECMWF 1.94); Tmin slightly better (1.87/1.90). Conclusion:
  the offset lives in the training target, not the features.
- Built IMD-direct daily Tmax/Tmin models
  (`src/train_daily_imd.py`, Safdarjung, 4 models). Dec 2024
  vs IMD: **ECMWF Tmax 1.03 — beats raw (1.55) and
  persistence (1.15), first model to beat persistence on IMD
  daily.** GFS Tmax 2.45 still worse than raw (1.42). Tmin:
  daily models beat raw but not hourly MOS (1.87) or
  persistence (1.00).
- Current best per target (IMD daily, Dec): Tmax = ECMWF
  daily MOS (1.03); Tmin = persistence (1.00), then hourly
  MOS GFS (1.87). Next ideas: more training years for daily
  models; IMD hourly truth (Gate 0); CPCB from laptop.

## 2026-11-30 — daily IMD models: all 7 points + 2023 data

- Extended `src/train_daily_imd.py` to all 7 points and
  fetched 2023 data (Previous Runs + IMD daily, all points).
  Data findings: 2023 Previous Runs has GFS temperature only
  (dewpoint/wind/precip all null) and NO ECMWF day1 at all —
  so 2023 helps GFS only. Daily features reduced to
  temperature-only for year consistency.
- Result (Dec 2024 vs IMD, 7-point mean MAE): adding 2023
  **fixed GFS daily** — Tmax 2.27→1.16 (raw 1.39,
  persistence 1.15; beats persistence at 4/7 points), Tmin
  2.38→1.08 (raw 5.96, persistence 1.00). ECMWF daily
  unchanged (Tmax 1.27, Tmin 1.48; both beat raw). Best
  single: ECMWF Tmax Safdarjung 1.05.
- Lesson recorded: daily models were data-starved (256
  train days); 619 days fixed them. More years = highest
  leverage. 2022 GFS Previous Runs may exist — worth a
  probe later.

## 2026-11-30 — hackathon build (demo within hours)

- Problem statement (MoES, shortlisted): next-day AQI/PM2.5
  forecaster with weather features + error chart + threshold
  alert. Built `src/train_daily_aqi.py`: tomorrow's 24h-mean
  PM2.5 per point → CPCB AQI/category, residual over
  persistence, ECMWF weather + boundary layer height
  (ERA5 archive; not in Previous Runs) + ventilation index
  features. Outputs: `daily_aqi_scores.{csv,md}`,
  `daily_aqi_alerts_dec2024.csv`, error chart
  `outputs/presentation/06_aqi_error_chart.png`.
- Results (Dec 2024 vs **CAMS interim — modelled, NOT
  measured**): mean MAE 25.1 vs persistence 25.3 µg/m³;
  AQI category accuracy 62% vs 63% — essentially tied.
  Alerts (AQI>300): high precision (1-2 FP/point), 2-3 FN.
  CAMS is smooth model output, so persistence is hard to
  beat; do not quote these as skill. Trainer auto-switches
  to CPCB when `data/cpcb/cpcb_<point>.csv` lands.
- Two-agent coordination: `docs/AGENT_COORDINATION.md`.
  Local agent owns CPCB fetch/OpenAQ/FIRMS/demo polish;
  Kavi owns modeling code/docs. As of 23:28 IST no local-
  agent commits were on GitHub yet (head f1eebfbd).

## Open items

- CPCB measured PM2.5 (retry from laptop / OpenAQ key).
- IMD hourly station truth access (Gate 0).
- Commercial vs non-commercial licence decision (blocks
  public launch; Open-Meteo free tier is non-commercial).
- Push laptop 1's local results + learning-curve records.
- Daily-AQI pollution product (offered, not yet approved).
- ConvGRU Phase 2 data prep — gated, not started.
- Quantile alert probabilities added to `train_daily_aqi.py`
  (q10/q50/q90 LightGBM → P(AQI>300) in alert text) +
  optional FIRMS fire-count feature (activates when
  `data/firms/fires_daily.csv` exists). Local agent's
  coordination updates accepted: claim-before-edit table,
  CPCB filename/format handoff (fetch_cpcb output must be
  mapped to `data/cpcb/cpcb_<point>.csv`, time,pm2_5),
  FIRMS file spec, no-tuning-against-CAMS rule.

## 2026-11-30 — CPCB fetch attempt from laptop (local agent)

- `pip install vayuayan`, then ran `python src/fetch_cpcb.py --city
  Delhi --year 2024`. It failed with **HTTP 404**, not a timeout. CPCB
  is reachable from the India network, but the city daily file
  `/AQI_daily/city_level/delhi/2024/delhi_2024.xlsx` is missing.
- Station level: the CPCB `file-path` lookup answers and returns
  hourly raw paths, e.g. `/Raw_data/1Hr/2024/site_5395_1Hr.csv`.
  However, `download-excel-file` returns 404 for those hourly files
  and for the station daily AQI files. The cause is probably a
  CPCB/vayuayan endpoint mismatch; this is unconfirmed.
- OpenAQ v3 fallback was not run because `OPENAQ_API_KEY` is not set in
  the process, user or machine environment.
- Mapped the nearest CAAQMS station to each of the 7 points, all within 1.2–3.3 km.
  The table is in `DATA_SOURCES.md` and is marked as candidates.
- **No `data/cpcb/cpcb_<point>.csv` was written.** I did not re-run
  `train_daily_aqi.py`, because it would still report
  `CAMS-interim` as the truth source. No new scores. Gate 0 CPCB truth
  is still open. Next step: set `OPENAQ_API_KEY`, then pull hourly
  PM2.5 for the mapped stations through OpenAQ. CPCB data appears in
  OpenAQ under provider "CPCB".

## 2026-12-01 — OpenAQ v3 fallback: no 2024 CPCB data (local agent)

- Set the OpenAQ key (user env var, not in git) and looked up the
  7 mapped CAAQMS stations on OpenAQ v3. All are present (provider
  "CPCB").
- **OpenAQ has a gap in CPCB data that covers all of 2024.** Each
  station has an older sensor that ends in Aug–Oct 2022 and a newer
  sensor that starts on 2025-02-18. For the 7 mapped stations, all 19
  PM2.5 sensors (old and new) returned 0 hourly rows for 2024. Spot
  checks of Anand Vihar, R K Puram, ITO and Gurugram Sector-51 for
  Jan, Jun and Dec 2024 also returned 0 rows.
- The only NCR PM2.5 series on OpenAQ with 2024 data is **AirNow
  "New Delhi"** (US Embassy, 28.636, 77.224; sensor 23534), ~6 km
  from the Safdarjung point. It is measured, but it is **not CPCB**
  and covers one point only. I did not use it, because the trainer
  would label it "CPCB-measured".
- **No `data/cpcb/cpcb_<point>.csv` written; `train_daily_aqi.py`
  not re-run; no new scores.** Truth is still CAMS-interim. Gate 0
  CPCB truth is still open.
- Options: (a) download the CPCB CCR 2024 hourly station files by
  hand in a browser (airquality.cpcb.gov.in → Data Repository), then
  convert them; (b) use the US Embassy series for Safdarjung only,
  with its own truth label (needs a trainer change by Kavi); (c) score
  on 2025 instead, using the new CPCB sensors on OpenAQ. That moves
  the test period away from Dec 2024 and needs a human decision.

- US Embassy measured-truth scoring ready (`src/score_aqi_embassy.py`):
  scores Safdarjung daily AQI vs US Embassy New Delhi PM2.5
  (OpenAQ, ~6 km away), labelled US-Embassy-measured, CPCB
  auto-switch untouched. Waiting on local agent to deliver
  `data/embassy/us_embassy_newdelhi_2024.csv` (time,pm2_5
  hourly IST) via OpenAQ key. Context: CPCB 2024 downloads
  404; OpenAQ CPCB sensors gap Oct 2022–Feb 2025 (local
  agent, 2026-12-01).
- BLH reproducibility + leakage fix (2026-12-01): added
  `src/fetch_blh.py` (ERA5 archive BLH for all points;
  laptops run it once). Daily AQI trainers now use
  PREVIOUS-day BLH/wind/ventilation aggregates (same-day
  observed aggregates would include post-issue hours).
  AGENTS.md invariant 3 updated: past observations lagged
  to before issue time are approved; same-day observed
  aggregates are leakage. Scores re-run after the fix.

## 2026-12-01 — first CPCB-measured truth: Safdarjung daily AQI (local agent)

- **CPCB data in:** the user downloaded by hand the CPCB CCR raw 1-hour
  2024 file for **site_109 "IMD Lodhi Road, Delhi - IITM"** (Mausam
  Bhawan, 2.1 km from the Safdarjung point). Converted to
  `data/cpcb/cpcb_delhi_safdarjung.csv`: 8,673 of 8,784 hours valid
  (98.7%), no duplicates or stuck values; monthly means range from Aug 23
  to Nov 186 µg/m³. Mapping is in `DATA_SOURCES.md`.
- Laptop setup after Kavi's 6e895c3: ran `src/fetch_blh.py` (7 points)
  and `src/fetch_airquality.py` (the CAMS files for the 6 non-Safdarjung
  points were missing on the laptop).
- `train_daily_aqi.py` (lagged BLH/wind, after 6e895c3): delhi_safdarjung
  truth = **CPCB-measured**; the other 6 = CAMS-interim. The CAMS points
  match Kavi's server run exactly.
- **Safdarjung, Dec 2024 test, truth CPCB-measured (30 days):** model MAE
  28.0 vs persistence 28.1 µg/m³; AQI category accuracy 60% vs 60%;
  alerts (AQI>300) TP 11 / FP 1 / FN 1. **best_iteration = 1**: early
  stopping kept a single tree, so the forecast is persistence. Every
  forecast AQI equals the previous day's actual. **No skill over
  persistence on measured truth.** The alerts are persistence alerts.
  The 1 FP is 28 Dec (forecast 308, actual 107). The earlier CAMS score
  for Safdarjung (24.0 vs 25.7, 70%) does not hold up on measured
  truth.
- Likely cause (not yet tested): CPCB 2024 only gives 9 training months
  (Jan–Sep, mean 62 µg/m³). Validation (Oct–Nov, mean 136) is a different
  regime, so the residual model can't improve on persistence.
  Ideas for Kavi: train on 2023 CPCB as well (if the user can download
  it), or validate with a time-series CV over the training data. Do not
  tune on Dec.
- **Trainer issues for Kavi (outputs not committed because of them):**
  (1) `daily_aqi_scores.md` header and chart subtitle use
  `out["truth"].iloc[0]`, so they say "Truth: CPCB-measured" over 6
  CAMS rows, and the mean MAE mixes truth sources. Truth should be
  labelled per row and CPCB/CAMS means reported separately.
  (2) `write_text()` has no `encoding=` and crashes on Windows (cp1252
  cannot encode "→"); the run on the laptop needed `PYTHONUTF8=1`.

- Trainer fixes (Kavi, 2026-12-01): (1) truth labelled per
  row in daily_aqi_scores.md + chart; CPCB and CAMS means
  reported separately, never averaged together. (2)
  encoding="utf-8" on all write_text (Windows cp1252 crash).
  (3) Root cause found for tiny training set: ERA5 archive
  BLH is null Jan-Jun 2024, and dropna() was discarding
  those rows (train effectively Jul-Sep only). Trainers now
  keep feature NaNs (LightGBM handles them); only
  target/persistence NaNs drop. (4) Optional `--cv` mode:
  expanding-window CV (4 folds, all pre-December) selects
  iteration count, retrain on Jan-Nov, test Dec once. On
  CAMS: MAE 23.9 vs persistence 25.3 (default mode 25.1).
  CPCB path must be re-run on the laptop; 2023 CPCB data
  (same manual download, concatenated into
  cpcb_<point>.csv) remains the strongest fix for the
  regime-shift problem.

## 2026-12-01 — all 7 points on CPCB-measured truth: daily AQI (local agent)

- **CPCB data in for all 7 points.** The user downloaded by hand the CPCB
  CCR raw 1-hour 2024 files for the 6 remaining candidate stations. Every
  site ID matches the mapping. Converted with the same QC for all
  stations (NaN dropped, 0 < pm2_5 < 1000, flatlines of ≥6 identical
  hours dropped: Gurugram 37 h, Noida 11 h). Hourly coverage after QC is
  89.8–99.2%. Per-station table is in `DATA_SOURCES.md`.
- Trainer at ef6878a (Kavi: per-row truth labels, utf-8, feature NaNs
  kept so Jan–Jun is back in training, `--cv` mode). All 7 points now
  report **CPCB-measured**; no CAMS rows remain.
- **Dec 2024 test, truth CPCB-measured, default mode (committed
  outputs):**

| point | MAE model | MAE persist | cat acc | (persist) | alerts TP/FP/FN | trees |
|---|---|---|---|---|---|---|
| delhi_safdarjung | 27.2 | 28.1 | 70% | 60% | 11/1/1 | 8 |
| delhi_palam | 30.3 | 32.3 | 57% | 53% | 12/4/3 | 8 |
| gurugram | 30.7 | 31.5 | 53% | 57% | 10/1/2 | 13 |
| noida | 41.0 | 47.9 | 52% | 38% | 9/2/3 | 30 |
| ghaziabad | 21.9 | 22.5 | 53% | 50% | 3/2/2 | 4 |
| faridabad | 21.8 | 23.1 | 47% | 43% | 4/1/1 | 13 |
| greater_noida | 24.6 | 27.3 | 45% | 41% | 4/2/2 | 15 |

  Mean: MAE 28.2 vs persistence 30.4 µg/m³; category accuracy 54% vs
  49%. 66 alerts (AQI>300) over 7 points.
- **`--cv` mode, same test:** mean MAE 29.2 vs 30.4; category 51% vs
  49%. Per point: Safdarjung 28.1 (tie), Palam 31.9, Gurugram **32.3
  (worse than persistence 31.5)**, Noida 43.4, Ghaziabad 20.6, Faridabad
  21.3, Greater Noida 26.8. Outputs not committed; both modes write to
  the same files.
- **Which mode to commit:** the script default, because it was the
  default before these scores existed. Picking whichever mode scores
  better on December would be tuning on the test set. Any future
  choice between modes must use pre-December criteria (e.g. the CV
  folds' own scores).
- **How to read this:** first measured-truth result. The model beats
  persistence on MAE at all 7 points in default mode, by 0.6–6.9 µg/m³
  (mean 2.2). That is small against 30 test days per point; no
  significance test yet. Trees are few (4–30). The Safdarjung chart
  shows the forecast is mostly yesterday's value, slightly damped, so
  it does not anticipate onsets. The alerts are mostly persistence
  alerts (e.g. 28 Dec false alarm: forecast 307, actual 107; 16 Dec
  onset missed). Honest claim: "modest, consistent improvement over
  persistence on CPCB truth". Do not claim skill at predicting
  episode onsets.
- **Trainer bug for Kavi:** `daily_frame` makes the target and lags with
  row-wise `shift()`, so whole days missing from CPCB misalign them
  (target becomes 2 days ahead). Affected rows: Greater Noida 17 empty
  days, Faridabad 8, Gurugram 1, Noida 1. In the test set, 25 Dec is
  empty at Noida and Greater Noida (n_test 29), so their 24 Dec row is
  scored against 26 Dec. Fix: reindex daily data to a full calendar
  before shifting. Also no minimum-hours rule for daily means (e.g.
  ≥18 h, as for CPCB's 24-h average). Noida has 11 December days with
  <18 valid hours.
- Next: 2023 CPCB files (site_109 first, then all 7) to give training
  a previous smog season, which is still the strongest fix (Kavi agrees).
  Embassy CSV is priority #2.

- Missing-day bug fixed (Kavi, 2026-12-01): daily frames in
  `train_daily_aqi.py` and `score_aqi_embassy.py` now
  reindex to a full calendar before shift() (row shifts
  across gaps silently misaligned lag/target), and daily
  PM2.5 means require >= 18 valid hours (CPCB rule), else
  NaN. Verified with synthetic gaps. CPCB scores from
  8ec099bb predate this fix — laptop re-run required;
  numbers may move slightly where days were missing/short.

## 2026-12-01 — calendar fix re-run + 2023 CPCB for Safdarjung (local agent)

- Re-ran on the laptop after Kavi's dd3223d (calendar reindex before
  shift, ≥18 h daily-mean rule). Truth CPCB-measured, all 7 points,
  Dec 2024, default mode:

| point | MAE model | MAE persist | cat acc | (persist) | alerts TP/FP/FN | n test days |
|---|---|---|---|---|---|---|
| delhi_safdarjung (2024 only) | 26.4 | 28.1 | 70% | 60% | 11/0/1 | 30 |
| delhi_palam | 30.9 | 32.3 | 57% | 53% | 12/4/3 | 30 |
| gurugram | 27.6 | 28.9 | 56% | 56% | 9/0/2 | 25 |
| noida | 42.2 | 45.6 | 54% | 38% | 5/1/1 | **13** |
| ghaziabad | 22.3 | 22.5 | 47% | 50% | 3/2/2 | 30 |
| faridabad | 20.1 | **19.5** | 52% | 57% | 3/1/0 | 21 |
| greater_noida | 24.4 | 26.0 | 46% | 46% | 4/1/1 | 24 |

  Mean MAE 27.7 vs persistence 29.0 µg/m³; category 54% vs 52%. The
  model beats persistence on MAE at 6 of 7 points; **Faridabad is now
  worse** (20.1 vs 19.5). Under the 18 h rule the test sets differ by
  point (13–30 days). Noida has only 13 scorable December days, too few
  to trust. Means across points with different n are rough.
- **2023 CPCB for Safdarjung:** the user downloaded site_109 2023 by hand
  (97.8% valid hours, smog season Nov 186 / Dec 146 µg/m³). Joined with
  2024. Fetched Safdarjung weather inputs for 2023 (2024 values
  identical). **Result: no improvement.** MAE 26.4 → **26.8** (persist
  28.1), category 70% → 67%, alerts 11/0/1 → 11/1/1 (28 Dec false
  alarm returns), trees 45 → 16. Other 6 points unchanged.
- **Caveat:** 2023 has **no ECMWF day-1 forecasts** (Open-Meteo Previous
  Runs limitation, see the 2026-11-30 IMD entry). The model saw the 2023
  winter only through persistence, lags, calendar and lagged ERA5
  BLH/wind; all forecast features were NaN. This is a weak test of
  "a previous winter helps", not proof that it doesn't. The 0.4 µg/m³
  change is within noise for 30 days.
- **Committed outputs = with 2023** (the planned change, decided before
  scoring). Reverting to 2024-only because it scored better on December
  would be test-set selection. The 2024-only Safdarjung result is
  recorded above for reference.
- **Honest claim now:** next-day PM2.5 on CPCB truth is a small
  improvement over persistence (mean ~1.3 µg/m³, 6/7 points). It does
  not anticipate onsets (16 Dec missed) and alerts are mostly
  persistence alerts.
- Options for Kavi (model side): (a) a 2023 forecast source with ECMWF
  or GFS weather fields, so 2023 rows have real features; (b) report
  results with per-point n and treat Noida's December as unreliable;
  (c) 2023 CPCB for the other 6 points only helps if (a) is solved.

## 2026-12-01 — benchmark vs IITM official forecast, Dec 2024 (local agent) — APPROXIMATE

- **Source:** CPCB daily "Air Quality Status for Delhi & NCR" bulletins
  `AQ-NCR-DDMMYYYY.pdf`, 1–31 Dec 2024 + 1 Jan 2025 (32 PDFs, all
  available). Note: **cpcb.nic.in's TLS certificate expired on
  2026-11-17**. cpcb.nic.in redirects to **cpcb.gov.in**, which serves the
  same `/uploads/AQM/` path with a valid certificate; certificate checks
  were never disabled. Wayback has no Dec 2024 copies.
- **Extracted:** from bulletin D, the "Forecast by IITM (Delhi)" category
  for D+1 (the first column; the parser checks that its date is D+1); from
  bulletin D+1, the actual Delhi AQI ("Average of past 24 hours at 4 PM",
  city average of ~38 stations). 31 IITM pairs; 30 days in common with our
  model (targets 2–31 Dec).
- **Methods:** IITM official; **our model** = committed default-mode
  daily AQI model (2055e50; the reproduction matched the committed MAEs
  exactly), with Safdarjung + Palam predicted PM2.5 averaged, then
  converted to CPCB AQI category; **persistence** = today's bulletin
  category.
- **Result (category accuracy vs actual Delhi city category, n=30):**

| method | exact category | within 1 category | Severe days hit (of 6) | Very Poor+ alert TP/FP/FN |
|---|---|---|---|---|
| IITM official | **67%** (20/30) | 97% | 5 | 11/2/2 |
| Our model (Safd+Palam) | 43% (13/30) | 93% | 1 | 11/1/2 |
| Tomorrow = today | 40% (12/30) | 93% | 4 | 11/2/2 |

  (IITM on all 31 pairs: 65%.)
- **Why "approximate":** we forecast a different quantity.
  (1) The city AQI is the worst sub-index across pollutants (PM10 often
  co-prominent); ours is PM2.5 only. (2) City = ~38-station average;
  ours = 2 stations. (3) City window ends at 4 PM; ours is a calendar day
  (00–24 IST). (4) Issue time: IITM's forecast comes out ~4 PM on day D;
  ours uses all of day D's data, which favours us.
- **The mismatch is large:** a *perfect* forecast of our own target
  (actual next-day Safd+Palam PM2.5 → category) scores only **67%**
  against the city category, the same as IITM. Our target's AQI is lower
  than the city AQI on 30/30 days (mean 250 vs 294). So this benchmark
  cannot separate forecast skill from target mismatch.
- **Honest reading:** on the official Delhi category, IITM beats us
  clearly (67% vs 43%) and catches Severe days (5/6 vs 1/6) and the
  28 Dec clean-out (forecast Moderate; we and persistence said Very
  Poor). Our model is only slightly better than persistence here
  (43% vs 40%), and our Very Poor+ alerts are equal to IITM's on TP/FN
  with one fewer FP. **Do not claim we beat the official forecast.**
  A fair comparison needs either a city-level target (mean of Delhi
  CPCB stations, all pollutants, 4 PM window) or IITM point forecasts.
- Scripts and per-day table are in the local agent's scratchpad, not
  committed. A permanent `src/` scorer would need the model owner's
  approval.

## 2026-12-01 — December 2024 demo site on Vercel (local agent)

- **Live:** https://ritu-air-ncr.vercel.app (Vercel project
  `ritu-air-ncr`, team dimensity, Hobby plan; deployed with
  `vercel --prod` from `web/`). Static site with no backend. Not
  connected to GitHub (Vercel's GitHub app has no access to the repo),
  so redeploy by hand: `cd web && vercel --prod`.
- **Model side (user-approved, under claim):** `src/train_daily_aqi.py`
  now also writes `outputs/daily_aqi_predictions_dec2024.csv`: date,
  point, truth, forecast/actual/persistence PM2.5 + AQI + category, one row
  per scored point-day (173 rows; Noida 13). Write-only addition: the
  model and the existing outputs are unchanged (byte-identical after
  re-run). Per-point MAEs from the CSV match the scorecard; all 57
  alerts match.
- **App side:** `web/scripts/export_data.py` reads only the committed
  outputs + `configs/delhi_ncr.yaml` (AGENTS.md: no re-running the model
  in the app layer) and writes `web/data/forecast.json`. It refuses to
  export if any truth label is not CPCB-measured. Alert probabilities
  are deliberately dropped.
- **Page:** date picker 2–31 Dec (default 16 Dec); 7 area cards with
  forecast AQI + CPCB category colour; actual AQI hidden until
  "Reveal"; alert banner when forecast AQI > 300 (no percentages);
  forecast vs actual vs "tomorrow = today" chart per area (actuals
  after the selected day hidden until reveal; hover tooltip; table
  view); scorecard "CPCB measured, Dec 2024" with notes on the
  18-hour rule, Noida's 13 days, and PM2.5-only AQI vs the official
  city AQI. Labelled "December 2024 replay, not a live forecast" and
  "research demo, not a health service". Checked at 1200 px and in a
  390 px frame (light/dark tokens; chart colours validated for CVD).
- **Not built (user decision):** live forecaster
  (`src/predict_live.py`), live home page, WhatsApp share buttons,
  PWA. Open issue if revisited: live boundary-layer height would come
  from Open-Meteo's forecast, but the model was trained on lagged ERA5
  observations, so live inputs would differ from training inputs.
  Model-owner sign-off needed.
- Still open (unchanged): final hosting is a joint decision
  (HANDOFF §6); Open-Meteo free tier is non-commercial only.

## 2026-12-01 — live forecast + /api/forecast.json (local agent)

- **New `src/predict_live.py`** (user-approved, under claim). It uses
  the same model as the Dec 2024 evaluation (`daily_frame` +
  `fit_model`, default mode). December is still never trained on, so
  the published scorecard describes this model. Writes
  `web/api/forecast.json` (contract v1).
- **Live inputs vs training:**
  - PM2.5: the same 7 CPCB stations via OpenAQ v3, same QC, ≥18 h
    per 24 h block.
  - ECMWF day-1 forecast: same Previous Runs API and same definition
    as training (exact match).
  - **Source swap: BLH / 10 m wind come from the Open-Meteo forecast
    API (`past_days`) instead of ERA5**, because ERA5 lags about 5 days.
    Same variables, units (m, km/h) and one-day lag; different model.
- **OpenAQ CPCB feed latency:** CPCB data arrives in batches.
  At 03:00 IST on 1 Dec, every station's latest value was about
  19:00 IST on 30 Nov (the US Embassy AirNow feed was ~1 h old). So
  the forecast is anchored to each station's last observation
  (`data_until`). "Today" = the 24 h up to it; "tomorrow" = the next 24 h.
  More than 12 h stale → "no data" (never guessed).
- **First live run (issued 2026-12-01 03:03 IST, data until 30 Nov
  19:00–20:00):** all 7 points ok. Forecasts stay close to today's
  values (as expected; persistence-like). Greater Noida 317 → 313
  Very Poor = alert. **Check:** Faridabad today 64 (Satisfactory) is
  much lower than its neighbours (183–317). It may be real; compare with
  CPCB's dashboard before trusting it.
- **Site:** home page now reads `/api/forecast.json` (the same source as
  the app). The December replay moved to `december.html`.
  `web/vercel.json` sets `Cache-Control: no-cache, max-age=0,
  must-revalidate`, `Access-Control-Allow-Origin: *` and
  `Content-Type: application/json; charset=utf-8` on
  `/api/forecast.json`. Verified with `curl -i` on
  https://ritu-air-ncr.vercel.app/api/forecast.json (200, all three
  headers). `docs/API_CONTRACT.md` now documents this endpoint
  exactly; the `/v1/...` endpoints are marked as planned.
- **Not automated:** the feed is a snapshot. It updates only when
  someone runs `python src/predict_live.py` (with `OPENAQ_API_KEY`) and
  then `cd web && vercel --prod`. A schedule (e.g. a nightly job at
  ~21:00 IST) is the next step for the app.
- **Finding for Kavi (model side):** in `train_daily_aqi.daily_frame`
  the comment says the `fcst_*` columns are "the +24h forecast valid
  tomorrow", but the code joins them on date D, so they are the day-1
  forecast **valid for day D (today)**. Not leakage, but the model
  never sees tomorrow's weather. `predict_live.py` matches the code
  as written. Using tomorrow's forecast could improve the
  model; it needs re-evaluation on the same December test.

## 2026-12-01 — Android app + home-screen widget (local agent)

- **`android/`**: "Ritu Air" (`com.ritu.air`), Kotlin, minSdk 26,
  target/compileSdk 37. It reads only
  https://ritu-air-ncr.vercel.app/api/forecast.json (feed v1, exactly as
  in `docs/API_CONTRACT.md`; unknown keys ignored; version ≠ 1 →
  "Update the app"). Data order: network → DataStore cache → bundled
  `sample_forecast.json` (copy of `web/api/forecast.json`, 2026-12-01,
  labelled "Sample data" when shown). `status: "no data"` → grey "No
  data", never a number.
- **Widget** (Glance 1.2.0), 4×2 and 2×1: wind icon + "Air quality" +
  area (default: chosen area, else the first alert, else Greater Noida);
  "Next 24 h" (never "Tomorrow" / "Live") AQI in its category colour +
  pill; 6-segment CPCB bar drawn as a bitmap with a marker; "Now …";
  alert text or a category tip; "Station data until h:mm a, d MMM". Tap
  opens the app. **App** (Compose M3): 7 rows (Now / Next 24 h), tap to
  set the widget's area, per-area share (alert or category text + site
  link), refresh, footer with `truth_note` + sources. WorkManager
  hourly + on app open + when a widget is added.
- **Build:** `./gradlew assembleDebug` succeeds → 
  `android/app/build/outputs/apk/debug/app-debug.apk` (15.6 MB). 6 JVM
  unit tests pass (sample parses; default area; no-data; version 2 →
  update; garbage input never throws; categories/date format).
  Stack: AGP 9.5.3 (built-in Kotlin), Kotlin 2.4.21, Gradle 9.6.0
  (wrapper generated from the SHA-256-verified official zip and
  pinned with `distributionSha256Sum`), Compose BOM 2026.09.00.
- **Environment differences from the task brief:** SDK is at
  `D:\adfiles` (not `%LOCALAPPDATA%\Android\Sdk`; that's what
  Android Studio is configured with). Android Studio's JBR is JDK 25,
  not 17; it builds fine, emitting Java 17 bytecode. Only platform 37.0
  is installed, but Compose BOM 2026.11.01 (Compose 1.13) needs
  **platform 37.1**, so BOM 2026.09.00 (Compose 1.12.1) is used. Install
  SDK Platform 37.1 to move up.
- **Not verified on a device:** no phone was connected (`adb devices`
  empty), and the emulator (`Medium_Phone_API_37.0`) cannot start: C:
  has 4.7 GB free and the AVD needs 12 GB. The widget layout has not
  been seen on a screen yet.

## 2026-12-01 — Android: Figma restyle, forecast notification, status-bar test (local agent)

- **Installed on the user's phone** (realme RMX3750, Android 15) via
  `adb install -r`: the app runs, fetches the live feed, and shows no crashes.
  A 4×2 widget was placed; screenshot checked.
- **Figma design applied** (user's "before click" / "after click" frames),
  using CPCB's 6 categories instead of the Figma's 3 levels, and "Data until …"
  instead of "Live" (user decision):
  - 4×2 widget = expanded card.
  - 2×1 widget = pill.
  - New opt-in **forecast notification**: collapsed = pill, expanded = card. It
    re-posts only when the forecast/area changes; sound only for a new
    Very Poor+ alert.
  - Category pill uses a pre-blended opaque colour (the translucent tint
    rendered pale on the realme launcher).
- **Status-bar centre pill:** apps can't draw there on Android 15.
  We tested the legitimate route once: an ongoing notification with
  `setRequestPromotedOngoing(true)` + `setShortCriticalText("AQI 231")`.
  Result on the phone: no promotion (record flags = ONGOING_EVENT only).
  The wind icon appears top-left; the centre capsule stays realme's
  (Fluid Cloud, which logs suggest is gated by realme's "Seedling" SDK).
  The test notification was removed. The code is kept behind a debug-only
  intent for Android 16+. Not done: an accessibility-overlay
  "fake island" (powerful permission, Play policy risk, can cover system
  pills and privacy dots).

## 2026-12-01 11:06 IST — live feed refresh (local agent)

- First run (default 18 h rule): data up to 08:00 IST, but 5 of 7
  stations had only 17 valid hours in their last 24 h (overnight OpenAQ
  CPCB gap) → only Noida and Ghaziabad had forecasts.
- The user wanted the app to look functional. New `--min-hours` flag
  in `src/predict_live.py` (default 18, unchanged). This run used
  `--min-hours 17`, which is **disclosed in the feed's `truth_note`**
  (shown by the site and the app). All 7 points ok; forecast_for
  2026-12-02; no alerts. Faridabad now 150 (Moderate), in line with
  neighbours (last night's 64 looks like a station blip).
- Deployed with `vercel --prod`; `curl -i` confirms 200 + the three
  headers. Scores/training still use the 18 h rule; this only affects
  which live stations are shown.

## 2026-12-01 — presentation material committed (local agent)

- Added `docs/PRESENTATION_BRIEF.md` (slide brief) and
  `outputs/presentation/slides/01–04_*.png`: replay, 7-area scorecard,
  vs IITM, GFS correction. Slide numbers match the logged results
  (CPCB/IMD truth, Dec 2024). The Android app was already pushed.
- Brief needs fixing before use (§4–5): the ECMWF features are the
  forecast for *today* (day D), not tomorrow; the input list wrongly
  includes humidity, wind direction and day-of-week; training is Jan–Sep
  (Oct–Nov is used only for early stopping).

## 2026-12-01 — judge-facing README (local agent)

- Rewrote `README.md` (it still described "planning / Phase 0"). It now
  covers: the problem statement + the 3 required features with links,
  live links (site, December replay, JSON feed, Android), how it works
  (plain language + Mermaid flow + model table with the *actual*
  features), results with CPCB/IMD truth (scorecard, replay, IITM
  benchmark, GFS correction) including where we lose, a repo map,
  how to run each part, data sources, limits and next steps.
- Screenshots in `docs/images/` (website live page 03:03 IST, December
  replay, Android app). All 44 README links/images checked to exist.

