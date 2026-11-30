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
