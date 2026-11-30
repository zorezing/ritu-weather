# Data Sources and Licenses

One row per dataset. Fill in download date and version when each
dataset is first fetched. Do not remove attribution rows.

| Dataset | Use in this project | Access | License / terms |
|---|---|---|---|
| ERA5 (Copernicus CDS) | Outer-halo training fields, surface + 500/850 hPa | `cdsapi`, free account | CC-BY, attribute ECMWF/Copernicus |
| ERA5-Land (Copernicus CDS) | Inner NCR box at 9 km: soil moisture, skin temperature | `cdsapi` | CC-BY, attribute ECMWF/Copernicus |
| NOAA GFS (AWS Open Data) | Live inference input, commercial-safe path | `s3://noaa-gfs-bdp-pds/`, unsigned boto3 | Public domain (US government) |
| Open-Meteo Previous Runs API | MOS training pairs from Jan 2024, fixed-lead forecasts | https://open-meteo.com/en/docs/previous-runs-api | Free for **non-commercial** use, CC BY 4.0 attribution |
| Open-Meteo Ensemble API | Ensemble mean/spread features | https://open-meteo.com/en/features | Free for non-commercial use, CC BY 4.0 |
| Open-Meteo Air Quality API (CAMS) | PM2.5/PM10/dust forecast features | https://open-meteo.com/en/features | Free for non-commercial use, CC BY 4.0 |
| CPCB CAAQMS stations | Measured PM2.5/PM10 truth for Delhi NCR | data.gov.in; `vayuayan` package https://pypi.org/project/vayuayan/ | Attribute CPCB / data.gov.in per its terms |

Pollution status (2026-11-30): CAMS PM2.5/PM10 hourly 2024 fetched for
all 7 points (`src/fetch_airquality.py`, `data/airquality/`). CPCB
measured history still NOT downloaded — `vayuayan` city/station
endpoints unreachable from the dev VM (retried 2026-11-30, city +
site_301; airquality.cpcb.gov.in times out). `training/train_pollution.py`
therefore trains against CAMS as interim target and auto-switches to
`data/cpcb/cpcb_<point>.csv` (time,pm2_5) when CPCB data lands —
retry `src/fetch_cpcb.py` from an India network (laptop). OpenAQ v3
is an alternative measured source but needs a free API key.

CPCB station → point mapping. **All 7 delivered on 2026-12-01** as
`data/cpcb/cpcb_<point>.csv` (time,pm2_5; hourly IST, labelled by hour
start). Each is the nearest CAAQMS station to its point; distances are
great-circle.

| Point | Point lat, lon | CPCB station (used) | Station lat, lon | Dist (km) | Valid hours kept | Flatline h dropped |
|---|---|---|---|---|---|---|
| delhi_safdarjung | 28.58, 77.21 | site_109 IMD Lodhi Road, Delhi - IITM (Mausam Bhawan) — **2023 + 2024** | 28.5918, 77.2273 | 2.1 | 2024: 8,673 (98.7%); 2023: 8,552 (97.6%) | 2024: 0; 2023: 12 |
| delhi_palam | 28.56, 77.10 | site_106 IGI Airport (T3), Delhi - IITM | 28.5628, 77.1180 | 1.8 | 8,711 (99.2%) | 0 |
| gurugram | 28.46, 77.03 | site_146 Vikas Sadan, Gurugram - HSPCB | 28.4501, 77.0263 | 1.2 | 8,293 (94.4%) | 37 |
| noida | 28.54, 77.39 | site_5122 Sector-116, Noida - UPPCB | 28.5692, 77.3938 | 3.3 | 8,490 (96.7%) | 11 |
| ghaziabad | 28.67, 77.45 | site_5081 Sanjay Nagar, Ghaziabad - UPPCB | 28.6854, 77.4538 | 1.8 | 8,465 (96.4%) | 0 |
| faridabad | 28.41, 77.31 | site_5340 New Industrial Town, Faridabad - HSPCB | 28.3907, 77.3006 | 2.3 | 7,964 (90.7%) | 0 |
| greater_noida | 28.47, 77.51 | site_1541 Knowledge Park-III, Greater Noida - UPPCB | 28.4727, 77.4820 | 2.8 | 7,892 (89.8%) | 0 |

Source: CPCB CCR Data Repository raw 1-hour files for 2024
(`Raw_Data_2024_site_<id>_<name>_1Hr.csv`), downloaded by hand in a
browser by the user and saved in `data/cpcb/raw/`. The automated CPCB
download endpoints return 404 (see below). Conversion QC, the same rule
for every station, fixed before any scoring: drop NaN; keep
0 < pm2_5 < 1000; drop flatlines (≥6 consecutive identical hourly
values; this removed Gurugram 11 Aug 13 h at 30.0 and 7 Oct 24 h at 69.3,
and Noida 24 Dec 11 h at 198.0). Station coordinates come from vayuayan's
bundled directory (Noida's from OpenAQ location 6988).
Safdarjung uses site_109, not the first candidate site_5395 "Lodhi
Road, Delhi - IITM" (0.7 km away), because site_109 is the file the user
downloaded.

Safdarjung 2023 (added 2026-12-01): CPCB CCR raw 1-hour file
`Raw_Data_2023_site_109_imd_lodhi_road_delhi_iitm_1Hr.csv`, same station,
downloaded by hand. Same QC, joined with 2024 into
`cpcb_delhi_safdarjung.csv` (17,225 h, 2023-01-01 to 2024-12-31; the
2024 part is byte-identical to before). Weather inputs for
Safdarjung were refetched for 2023–2024 with `src/fetch_openmeteo.py` and
`src/fetch_blh.py`; the 2024 values are identical. 2023 has no ECMWF
day-1 forecast columns (all null; known Open-Meteo Previous Runs limitation).

Live feed (2026-12-01, `src/predict_live.py`): the same 7 stations
via **OpenAQ v3** (locations 5634, 5650, 301, 6988, 10919, 10920, 6978;
provider CPCB; newest PM2.5 sensor), with the same QC. OpenAQ receives CPCB
data in batches (latest value often ~19:00 IST until the next batch).
Live BLH and 10 m wind: **Open-Meteo forecast API** (`past_days`) in
place of ERA5 (which lags ~5 days); ECMWF day-1 weather: Open-Meteo
Previous Runs API (same as training).

Whole days with no data (fixed in the trainer at dd3223d, which reindexes
by calendar and requires ≥18 h per daily mean): Greater Noida 17 (incl. 25 Dec),
Faridabad 8, Gurugram 1, Noida 1 (25 Dec), others 0.

Noida: CPCB's nearest-station lookup returned site_100427
(Sector-110, Noida-UPPCB), but that station is not in the bundled
directory and may not cover 2024. Sector-116 is used instead.
Download status from the laptop's India network on 2026-11-30:
airquality.cpcb.gov.in is reachable, and the `file-path` lookup returns
`/Raw_data/1Hr/2024/site_<id>_1Hr.csv`. However, the
`download-excel-file` endpoint returns **HTTP 404** for that hourly
file and for the city/station daily AQI files, with vayuayan 2026 current release.
The OpenAQ v3 fallback is blocked because `OPENAQ_API_KEY` is not set.
Update 2026-12-01: OpenAQ v3 has **no CPCB data for 2024**. Its CPCB
sensors stop in late 2022 and restart on 2025-02-18. The only 2024 NCR
PM2.5 series on OpenAQ is AirNow "New Delhi" (US Embassy, location
8118, sensor 23534). It is measured but not CPCB, so it is not used as
CPCB truth.
| IMD gridded rainfall & temperature | Daily rain 0.25 deg, Tmax/Tmin 1 deg truth | IMD Pune; `imdlib` https://pypi.org/project/imdlib/0.4.0/ | Check IMD Data Supply Portal terms per series; commercial use needs permission |
| IMD station data (Safdarjung/Palam) | Headline verification truth if obtainable | IMD Data Supply Portal | Some series open, others enrolment/charges — verify before use |
| NASA IMERG (GPM) | Satellite rain verification, 0.1 deg half-hourly | https://registry.opendata.aws/nasa-gpm3imergde/ | CC BY 4.0, attribute NASA/JAXA GPM |
| MOSDAC INSAT-3DR/3DS (ISRO) | Cloud/fog/rain-rate nowcast context | MOSDAC portal, free registration | Per MOSDAC/ISRO terms |
| Copernicus DEM GLO-30 | Elevation, roughness, slope (static) | AWS Open Data / OpenTopography | Free, attribute Copernicus |
| ESA WorldCover | % urban / % water per grid cell (static) | ESA / AWS Open Data | Free, attribute ESA |
| ISRIC SoilGrids | Soil sand/clay fractions (static) | ISRIC WCS/GeoTIFF | Free, attribute ISRIC |

## Rules

- ERA5 is a training input, never the headline test truth.
- CAMS air-quality fields are modelled, not measured — always verify
  against CPCB stations.
- If any source's terms change, update this file in the same commit.
