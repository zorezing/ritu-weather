# Ritu Weather — Revised Delhi NCR Plan (v2)

**Date:** 2026-11-30
**Status:** Revised plan, supersedes the generic India edition in `regional_ai_weather_forecasting_documentation.md`
**Target:** Delhi NCR — Delhi (Safdarjung/Palam), Gurugram, Noida, Ghaziabad, Faridabad, Greater Noida
**Repo:** `ritu-weather` under GitHub user `zorezing` (created 2026-11-30, public, empty at creation; scaffold push requires the Muse GitHub App to be granted access to this repo in its installation selection)
**Budget:** 100% free / open data for v1. No paid APIs.

---

## 1. What changed from v1, and why

| v1 (generic India) | v2 (Delhi NCR) | Reason |
|---|---|---|
| One target city, one center pixel | **6 NCR points** from a small inner grid | NCR is ~55,000 km² and ~30M people. Gurugram (Aravalli edge), Noida (Yamuna), and central Delhi do not share one microclimate. A single pixel cannot honestly be called an "NCR forecast." |
| 500 km box at 24×24 (~20 km/cell) | **Two-scale:** outer halo 600–800 km coarse + inner NCR box ~120 km at ~9 km | ERA5 is 31 km, GFS 28 km. A 20 km grid is upsampling, not resolution. Delhi's urban heat island is 1–2 pixels at that size. The inner box uses ERA5-Land (9 km) so the city is actually resolved. |
| Standalone ConvGRU first | **MOS first, ConvGRU only if it beats MOS** | v1 itself admits Hybrid MOS wins at 24–72 h. ECMWF/GFS are already strong on Delhi temperature. A tabular LightGBM MOS baseline can be built in days and sets the bar any neural model must clear. |
| Train on ERA5, test on ERA5 | **Test on IMD/CPCB observations** | Testing on ERA5 measures how well the model copies ERA5, including its biases. Delhi skill must be measured against Safdarjung/Palam and CPCB stations. |
| Targets: T, RH, wind, rain probability | **+ Heat index / wet-bulb, fog risk, PM2.5/AQI, ventilation index** | Delhi's high-impact weather is heatwaves (May–Jun), fog + smog (Nov–Jan), dust storms (Apr–Jun), and monsoon cloudbursts (Jul–Sep). Temperature alone misses all four. |
| RMSE/MAE/Bias only | **+ Categorical rain scores, Brier/reliability, seasonal and per-city breakdowns** | RMSE hides rain false alarms. Delhi rain is mostly dry days with rare intense events — categorical scores are mandatory. |
| "Train in <1 hour on Colab" | **Realistic 8–10 week part-time timeline, CDS downloads in week 1** | 10 years hourly = 87,600 timesteps. Copernicus CDS queues take days. Data engineering is ~80% of the work (v1 was right about this). |
| MJO/ENSO/IOD daily scalars as inputs | **Dropped as 24 h inputs; kept only as seasonal context in analysis** | ENSO/IOD evolve over months. They cannot improve a tomorrow forecast and mostly add noise/leakage risk. |

**Non-goals for v1:** global simulation, >72 h forecasts, radar nowcasting model (we will *display* satellite/radar context, not train a nowcaster), commercial launch (see license note in §9).

---

## 2. Delhi NCR weather drivers the design must respect

1. **Western disturbances (Dec–Mar):** Upper-air troughs from the west bring winter rain, temperature drops, and post-system fog. The 500 hPa geopotential pattern *west* of Delhi matters — this is why the halo must extend further west/northwest than east.
2. **Heatwaves (Apr–Jun):** 45 °C+ maxima, hot dry westerlies from Rajasthan/Thar, high nighttime minima in the urban core. Soil moisture and urban fraction drive the Delhi–rural gap.
3. **Dust storms / aandhi (Apr–Jun):** Thar dust advected on strong westerlies, PM10 spikes, visibility crashes. Needs PM10 + low-level wind, not just rain variables.
4. **Southwest monsoon (late Jun–Sep):** Moisture flux from the Arabian Sea and Bay of Bengal (850 hPa), monsoon trough position over the Indo-Gangetic plain, localized convective cloudbursts. Rain is convective and patchy — a 28 km model pixel will often rain in the wrong NCR city.
5. **Post-monsoon smog (Oct–Nov):** Stubble burning in Punjab/Haryana + Diwali + falling temperatures + calm winds. PM2.5 is driven by *upwind* emissions and ventilation, exactly the "upwind halo" logic applied to air quality.
6. **Winter fog (Dec–Jan):** Radiation fog under inversions, T–Td spread near zero, calm wind, high aerosol loading. Needs boundary-layer height, inversion strength, and PM2.5 — none of which were in v1's variable list.
7. **Urban heat island:** Built-up Delhi runs several degrees warmer at night than surrounding rural Haryana/UP. Any model without a real urban-fraction / land-surface signal at ≤9 km will systematically under-forecast Delhi nighttime minima.

**Forecast points (approximate — verify exact station coordinates before coding):**

| Point | Approx. lat/lon | Note |
|---|---|---|
| Delhi — Safdarjung | 28.58, 77.21 | IMD primary Delhi station; use as headline verification point |
| Delhi — Palam | 28.56, 77.10 | Airport, second IMD point |
| Gurugram | 28.46, 77.03 | Aravalli foothills influence |
| Noida | 28.54, 77.39 | Yamuna floodplain |
| Ghaziabad | 28.67, 77.45 | NE NCR, industrial |
| Faridabad | 28.41, 77.31 | South NCR |
| Greater Noida | 28.47, 77.51 | Optional 7th point |

---

## 3. Two-scale architecture (replaces single 24×24 box)

```
Outer halo (context / advection)          Inner NCR box (prediction)
~700 km x 700 km, ~0.25 deg               ~120 km x 120 km, ~0.1 deg (9 km)
ERA5 / GFS surface + 500/850 hPa          ERA5-Land / GFS, static terrain at 9 km
        |                                          |
        +---------->  Fusion head  <---------------+
                     (per-city outputs)
              6 points x leads +6/+12/+24/+48 h
```

- **Outer halo:** Captures western disturbances, monsoon trough, Thar dust source, and Punjab/Haryana upwind air. Coarse is fine — its job is *what is coming*, not local detail.
- **Inner box:** Resolves the Aravalli ridge (SW), Yamuna corridor (E), and urban extent. Static features (elevation mean/std, slope, % urban, % water, soil) are aggregated at 9 km, where they still carry signal.
- **Outputs are per-city, direct-horizon** (+6/+12/+24/+48 h), never recursive 1-hour rollouts (avoids lateral-boundary decay, as in v1).
- **v1 of the code is tabular, not convolutional:** each city/lead gets a LightGBM MOS model whose features are the raw GFS/ECMWF forecast for that point + halo summary statistics (e.g., mean 850 hPa wind over the west sector, 500 hPa height anomaly NW of Delhi) + persistence + calendar. The ConvGRU branch is Phase 4, gated (§7).

---

## 4. Free data inventory (Delhi NCR)

### 4.1 Ground truth — in priority order

| Priority | Source | What | Access / license |
|---|---|---|---|
| 1 | **IMD stations (Safdarjung, Palam)** | Hourly/daily Tmax/Tmin, RH, wind, rain, fog | IMD Data Supply Portal. Some series open, others need enrolment and may carry charges — check before promising "free" in any public README. Commercial reproduction needs IMD permission. |
| 2 | **CPCB CAAQMS stations** | PM2.5, PM10, NO2, SO2, CO, O3 at 58 Delhi stations (plus NCR) | Via data.gov.in; free Python/R downloaders exist, e.g. `vayuayan` on PyPI: https://pypi.org/project/vayuayan/ |
| 3 | **IMD gridded data** | Daily rainfall 0.25° (1901–present), Tmax/Tmin 1° | Free download via IMD Pune; Python: `imdlib` https://pypi.org/project/imdlib/0.4.0/ |
| 4 | **NASA IMERG (GPM)** | 0.1° half-hourly satellite rain; Early Run ~4 h latency | AWS Open Data / GES DISC, CC BY 4.0: https://registry.opendata.aws/nasa-gpm3imergde/ and Zarr mirror https://registry.opendata.aws/dynamical-nasa-imerg/ |

**Rule:** ERA5 is a *training input and gap-filler*, never the headline test truth. If IMD hourly station data cannot be obtained free, say so in the README and verify against IMD daily gridded + CPCB instead — do not silently substitute ERA5.

### 4.2 Training / live forecast inputs

| Source | Use | Notes |
|---|---|---|
| **ERA5 (Copernicus CDS)** | 10-year hourly outer-halo training fields (surface + 500/850 hPa) | Free via `cdsapi`, CC-BY. Request in 1-year chunks; expect multi-day queues. Start downloads in week 1. |
| **ERA5-Land (Copernicus CDS)** | Inner-box soil moisture, skin temperature, 2 m T/RH at 9 km vs ERA5's 31 km | Paper: https://centaur.reading.ac.uk/106796/1/essd-13-4349-2021.pdf — land delay is 2–3 months, so training only, not live. |
| **NOAA GFS (AWS Open Data)** | Live inference input, commercial-safe | `s3://noaa-gfs-bdp-pds/`, 0.25°, cycles 00/06/12/18 UTC. Unsigned `boto3` access. Budget 3–5 h after cycle time for file availability. |
| **Open-Meteo Previous Runs API** | MOS training pairs: what GFS/ECMWF *forecast* 24/48 h before each valid hour, from Jan 2024 | Docs: https://open-meteo.com/en/docs/previous-runs-api — `_previous_day1` = forecast issued 24 h before valid time. Free for **non-commercial** use only (see §9). |
| **Open-Meteo Ensemble API** | Probabilistic features: ECMWF/GFS ensemble mean + spread (up to 51 members) | Overview: https://open-meteo.com/en/features — spread is a strong rain/temperature uncertainty feature for MOS. |
| **Open-Meteo Air Quality API (CAMS)** | PM2.5/PM10/NO2/O3/dust forecast features | Same features page. Modelled grid data — verify against CPCB measured stations, do not present CAMS as measurement. |
| **MOSDAC / INSAT-3DR & 3DS (ISRO)** | Half-hourly cloud, fog, and rain-rate (HEM) products for nowcast context and fog features | Free registration portal (MOSDAC). Background: https://en.wikipedia.org/wiki/MOSDAC |
| **Copernicus DEM GLO-30 + ESA WorldCover** | Static elevation/roughness/slope, % urban/water per 9 km cell | Free GeoTIFF (AWS Open Data / ESA). Aggregate once, cache forever. |
| **ISRIC SoilGrids** | Soil sand/clay for thermal inertia | Free, 250 m. Lower priority than soil *moisture* (ERA5-Land) for Delhi. |

### 4.3 Variables (v2 list)

- **Surface:** T2m, Td2m/RH, U10/V10, MSLP + 6 h tendency, precipitation, shortwave radiation, cloud cover
- **Upper air:** Z500, T850, U850/V850, plus 925 hPa wind/RH (low-level jet / moisture feed)
- **Boundary layer (new):** Boundary-layer height, CAPE/CIN where available — required for fog and convection, missing in v1
- **Land (new):** ERA5-Land soil moisture (0–7 cm, 7–28 cm), skin temperature
- **Air quality (new):** PM2.5, PM10 (CPCB measured + CAMS forecast), dust
- **Derived (free, no new data):** Heat index, wet-bulb temperature, ventilation index (mixing depth × wind — the same index IITM/IMD use for Delhi dispersion), fog-risk score (T–Td spread, wind, BLH), T–Td spread itself
- **Calendar:** sin/cos hour-of-day, day-of-year. **Not** ENSO/MJO/IOD as model inputs (analysis only).

---

## 5. Targets and leads

For each of the 6–7 NCR points, at leads **+6 h, +12 h, +24 h, +48 h**:

- Temperature 2 m (°C), dewpoint/RH, wind speed + direction (10 m)
- Precipitation: probability of >0.5 mm in the lead window **and** expected amount (dual head, as in v1 — keep this, it was correct)
- PM2.5 (µg/m³) and derived CPCB AQI category — Delhi-only headline, NCR points where CPCB stations exist
- Derived alerts (deterministic transforms of the above, clearly labelled as derived): heat index, fog risk (low/moderate/high), ventilation/dispersion category

Validate temperature first (smooth field), then wind/RH, then PM2.5, then rain last (chaotic, as v1 advised).

---

## 6. Phased roadmap with decision gates

### Phase 0 — Data plumbing + raw baselines (Week 1)
- Create `ritu-weather` repo (redo GitHub sign-in), set up repo structure (§10), CDS account, download static rasters.
- Fetch Open-Meteo Previous Runs (Jan 2024–present) + Archive/ERA5 for the 6 points; fetch CPCB PM2.5 history; fetch IMD gridded rain/T.
- Score **raw GFS, raw ECMWF, and persistence** against IMD/CPCB truth. This table is the bar for everything else.
- **Gate 0:** If IMD hourly truth is unavailable free, lock the fallback truth (IMD daily gridded + CPCB) and document it. Do not proceed on ERA5-as-truth.

### Phase 1 — LightGBM MOS baseline (Weeks 2–3)
- One LightGBM model per target per lead (or multi-output with lead as a feature — start simple: per-lead).
- Features: raw forecast at that lead, ensemble mean/spread, persistence (last observed), halo sector means, calendar, soil moisture, PM2.5 lag for the AQI model.
- Chronological split only, e.g. Train Jan 2024–Jun 2025, Validate Jul–Dec 2025, Test Jan 2026–present (adjust to actual data availability; never shuffle).
- **Gate 1:** MOS must beat raw GFS/ECMWF on test MAE for T2m at +24 h, per season. If it does not, debug features/truth before any neural work.

### Phase 2 — ERA5/ERA5-Land halo dataset (Weeks 3–5, downloads start Week 1)
- CDS requests in 1-year chunks for the outer halo (surface + pressure levels) and inner box (ERA5-Land).
- Regrid with `xarray`/`rioxarray`; build static 9 km features; leakage-free normalization (train-split statistics only).
- Store as Zarr/NetCDF with a data card: source, version, download date, license, known gaps.

### Phase 3 — Error charts + live pipeline v1 (Weeks 5–6)
- Automated 6-hourly job aligned to GFS cycles: fetch GFS f000 + forecast leads (or Open-Meteo JSON as fallback), run MOS, write forecast + later append realized errors.
- Dashboard (static HTML/Plotly is enough): forecast vs observed, lead-time error curves, seasonal breakdown, per-city table.
- **Gate 2:** Live pipeline runs unattended for 7 days with <1 missed cycle. Latency budget is minutes (download + regrid), not milliseconds — state it honestly.

### Phase 4 — ConvGRU halo model, only if gated in (Weeks 7–10)
- Dual-branch Conv2D+GRU (dynamic) + shallow CNN (static), fusion head with the raw GFS +24 h forecast concatenated (Hybrid MOS form from v1).
- Direct +6/+12/+24/+48 h heads; Huber loss for continuous fields; BCE + weighted L1 for rain.
- **Gate 3 (kill criterion):** The ConvGRU must beat Phase 1 LightGBM MOS on the *same* held-out test period, same truth, by a pre-registered margin (suggest ≥5% MAE improvement on T2m at +24 h, and no worse Brier score on rain). If it does not, ship the MOS model and publish the negative result — that is still a successful project.

### Phase 5 — Hardening (ongoing)
- Drift monitoring: monthly bias by city/season; retrain cadence; input-channel dropout robustness (from v1) so one missing feed degrades gracefully.
- Extreme-day report: heatwave days, heavy-rain days, severe-AQI days scored separately. Do **not** oversample extremes in training without also reporting the false-alarm cost on normal days.

---

## 7. Evaluation protocol (non-negotiable)

- **Truth hierarchy:** IMD station > CPCB station > IMD gridded > IMERG (rain) > ERA5 (last resort, flagged).
- **Baselines always shown:** Persistence, raw GFS, raw ECMWF, Ridge MOS, LightGBM MOS, (later) ConvGRU.
- **Continuous metrics:** MAE, RMSE, mean bias — by lead, by city, by season: Winter (Jan–Feb), Pre-monsoon (Mar–May), Monsoon (Jun–Sep), Post-monsoon (Oct–Dec).
- **Rain metrics:** POD, FAR, CSI at >0.5 mm and >10 mm thresholds; Brier score + reliability diagram for probability.
- **AQI metrics:** MAE on PM2.5, category accuracy (Good/Satisfactory/Moderate/Poor/Very Poor/Severe per CPCB NAQI).
- **Splits:** Chronological only. Normalization statistics from train split only. No feature may use information from after the forecast issue time (check ensemble and "previous day" fields carefully — this is the easiest leak to introduce).
- **Pre-register Gate 3** before training the ConvGRU, so the comparison cannot be moved after seeing results.

---

## 8. Risk matrix (v2)

| Risk | Delhi-specific form | Mitigation |
|---|---|---|
| ERA5→GFS domain shift | Different precip/radiation definitions; GFS files 3–5 h late | Train MOS on Previous Runs (already in "forecast space"), fine-tune halo model on GFS f000 archive, monitor monthly bias |
| Convective rain misplacement | Storm rains on Noida, model says Delhi | Probability + categorical scores, IMERG verification, never headline a single deterministic rain amount for NCR |
| Fog/smog busts | Inversion + aerosol not in surface fields | BLH + PM2.5 + ventilation features; INSAT fog product as context; score fog-risk as a classifier, not a temperature side-effect |
| Urban heat island bias | Nighttime minima too cold in core Delhi | 9 km inner box, % urban + skin temperature, per-city bias correction in MOS |
| CDS queue delays | Weeks lost waiting for ERA5 | Start Week 1, 1-year chunks, Phase 0/1 proceed on Open-Meteo meanwhile |
| License breach | Open-Meteo free tier is non-commercial; IMD commercial use needs permission | Keep v1 non-commercial, attribute CC-BY sources, GFS/AWS path for any future commercial version (§9) |
| Overfitting extremes | Oversampled heatwaves → false alarms | Report extreme and normal days separately; cap oversampling; validate on a full untouched year |
| Single-point truth gaps | CPCB/IMD stations go offline | Multi-station median per city, gap flags in data card, graceful fallback to gridded truth |

---

## 9. License and attribution checklist

- **Open-Meteo:** Free for non-commercial use, CC BY 4.0 attribution. A public/commercial launch needs their paid tier or self-hosting. Decide before building a public dashboard.
- **ERA5 / ERA5-Land / CAMS (Copernicus):** CC-BY — attribute ECMWF/Copernicus.
- **NOAA GFS:** Public domain (US government) — commercial-safe.
- **NASA IMERG:** CC BY 4.0 — attribute NASA/JAXA GPM.
- **IMD data:** Check the Data Supply Portal terms for the exact series used; commercial reproduction requires permission.
- **CPCB data:** Attribute CPCB / data.gov.in per its terms.
- Keep a `DATA_SOURCES.md` in the repo with one row per dataset: name, URL, license, download date, version.

---

## 10. Repo structure for `ritu-weather`

```
ritu-weather/
  README.md                  # what it is, Delhi NCR scope, how to run, honest skill numbers
  DATA_SOURCES.md            # licenses + attribution (see section 9)
  docs/
    PLAN_v2.md               # this document
    EVALUATION.md            # metrics, splits, Gate 3 pre-registration
  configs/
    delhi_ncr.yaml           # points, halo/inner boxes, leads, variables
  src/
    fetch_openmeteo.py       # Previous Runs + Archive + Ensemble + Air Quality
    fetch_cpcb.py            # CPCB stations via data.gov.in / vayuayan
    fetch_imd.py             # IMD gridded rain/T via imdlib
    fetch_gfs.py             # unsigned S3 GFS f000 + forecast leads
    fetch_era5.py            # CDS requests (outer halo + ERA5-Land inner)
    features.py              # halo sector means, calendar, derived indices
    train_mos.py             # LightGBM MOS per target/lead
    evaluate.py              # baselines, seasonal/per-city metrics, rain scores
    predict_live.py          # 6-hourly live inference
  notebooks/                 # EDA only; no production logic lives here
  data/                      # gitignored; data cards committed instead of data
  models/                    # gitignored binaries; model cards committed
  outputs/                   # error charts, dashboard HTML
  tests/                     # leakage tests: no feature uses future data
```

**Tech stack:** Python 3.11+, `requests`, `xarray`, `rioxarray`, `cdsapi`, `boto3` (unsigned), `lightgbm`, `scikit-learn`, PyTorch (Phase 4 only), `matplotlib`/`plotly`.
**Hardware (honest):** MOS phases run on any laptop. Phase 4 wants 16 GB RAM, ~50–100 GB SSD for cropped NetCDF/Zarr, and one consumer GPU (RTX 3060+) or Colab T4 with checkpointing for disconnects. Update 2026-11-30: the user has two RTX 4050 laptops (6 GB VRAM each). The NCR grids are tiny (inner ~14×14, halo ~30×30), so ConvGRU-lite fits in ~2 GB VRAM with AMP + gradient accumulation (`configs/train_low_vram.yaml`). The two laptops split the job list via the shared registry in `training/` (no DDP — see `docs/TRAINING_2LAPTOP.md`); a stdlib dashboard (`training/dashboard.py`) shows live progress.

---

## 11. Open decisions for the project owner

1. **Commercial or non-commercial?** Determines whether Open-Meteo can stay in the live path.
2. **Headline point:** Safdarjung only for v1 public numbers, with other NCR cities as secondary? (Recommended: yes — one honest headline, six honest breakdowns.)
3. **IMD hourly station data:** Apply for enrolment now, or accept daily gridded truth for v1?
4. **GPU access:** Local RTX, Colab, or CPU-only (MOS-only project)? Phase 4 depends on this.
5. **Dashboard audience:** Personal/research only, or public? Affects license, uptime, and how alerts (heat/fog/AQI) must be worded — derived alerts are not IMD warnings and must say so.

---

## 12. Immediate next steps (in order)

1. Recreate the `ritu-weather` GitHub repo (sign-in failed last time) and commit this plan as `docs/PLAN_v2.md`.
2. Register for Copernicus CDS and submit the first ERA5/ERA5-Land requests — the queue clock starts now.
3. Run Phase 0: Previous Runs + CPCB + IMD gridded fetch for the 6 points, and publish the raw GFS/ECMWF/persistence score table.
4. Build the LightGBM MOS baseline (Phase 1) and check Gate 1.
5. Only then decide on Phase 4 ConvGRU, with Gate 3 pre-registered.

*End of v2 plan. Changes from v1 are summarized in §1; the original v1 document is retained for reference.*
