# Agent coordination (two AIs, one repo)

Two AI agents work on this repo: **Kavi** (server-side, pushes
via GitHub API) and a **local agent** on the user's laptop.
Goal: no edit conflicts, no duplicated work.

## Hackathon context

MoES problem statement: "Air Pollution and Weather
Forecasting, Delhi NCR" — shortlisted. Required features:
1. Next-day AQI/PM2.5 forecaster with weather features
2. Error chart
3. Alert when forecast crosses a threshold

AQI is the headline product; weather correction is the
supporting evidence. CPCB measured data is Gate 0 truth;
CAMS is interim only (never quote CAMS scores as skill).

## Division of work

**Local agent (user's machine — only it can reach CPCB):**
- CPCB fetch (`pip install vayuayan`, then
  `python src/fetch_cpcb.py`) from the Indian network
- OpenAQ v3 API key registration as backup (user does the
  signup; agent wires the key via env var, never in git)
- CPCB → trainer format: `fetch_cpcb.py` writes
  `data/cpcb/<city>_aqi_<year>.csv` (or `<station-id>_<year>.csv`),
  but `train_pollution.py` reads `data/cpcb/cpcb_<point>.csv`
  with columns `time,pm2_5` (hourly, IST). Map the nearest CPCB
  station(s) to each of the 7 points and write those files,
  otherwise the trainer silently stays on CAMS. Record the
  station → point mapping in `DATA_SOURCES.md`.
- FIRMS fire-count download (Punjab/Haryana) if adopted —
  deliver as `data/firms/fires_daily.csv` with columns
  `date,fire_count_punjab,fire_count_haryana` (IST date).
  Kavi wires it into the trainer; the local agent does not
  edit trainer code.
- Demo polish on the laptop (dashboard, presentation run)

**Kavi (server-side):**
- Daily-AQI forecaster: tomorrow's 24h-mean PM2.5 → CPCB
  AQI + category, all 7 points, category-accuracy scoring
- Threshold alert (AQI category thresholds, GRAP-aligned),
  with probabilities via LightGBM quantile regression
  ("62% chance tomorrow is Very Poor") — cheap, do it in
  batch one even if the demo is close
- Boundary layer height + ventilation index features
- PM2.5 error-chart page (predicted vs actual, vs
  persistence)
- LOG.md, docs, scorecard

## Rules (both agents)

1. `git pull` before starting work and before pushing.
2. Never edit the same file in the same session. **Claim
   before editing:** add a line to the "Active claims" table
   below, commit + push that alone, then start. Remove the
   line when done. A commit message only records an edit
   after the fact, so it cannot prevent a clash.
3. Never touch `runs/claims|results|metrics`, `data/`
   contents, or generated `outputs/` by hand (see
   AGENTS.md).
4. Truth labelling always: IMD/CPCB = measured;
   ERA5/CAMS = interim stand-ins.
5. Record every result in `docs/LOG.md` with date, truth
   source, and test period.
6. December 2024 test set stays sacred; chronological
   splits only; MOS targets are residuals.
7. When CPCB data lands (`data/cpcb/cpcb_<point>.csv`),
   re-run all pollution scoring against it before quoting
   any number.
8. No tuning against CAMS. Until CPCB lands, CAMS runs only
   prove the pipeline works.

## Active claims

| Agent | File(s) | Since (IST) |
|---|---|---|
| Kavi | `src/train_daily_aqi.py` (per-row truth labels, utf-8 writes, optional CV iteration selection), `src/score_aqi_embassy.py` (utf-8), `docs/LOG.md` | 2026-12-01 01:30 |
