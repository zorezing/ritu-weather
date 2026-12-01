"""Live next-day PM2.5 / AQI forecast for the 7 NCR points -> web/api/forecast.json.

EXPERIMENTAL. Uses the SAME model as the December 2024 evaluation
(train_daily_aqi.daily_frame + fit_model, default mode: train < 2024-10-01,
early stopping on Oct-Nov, December never used), so the published Dec 2024
scorecard describes this model. It is only modestly better than
"tomorrow = today" and does not anticipate episode onsets.

Anchor A = end of the station's latest hourly value (OpenAQ receives CPCB data
in batches; it often stops around 19:00 IST until the next batch). "Day D" =
the 24 h ending at A (the trainer uses calendar days; with A near 19:00-24:00
IST the windows line up). Forecast = mean PM2.5 of the 24 h after A, reported
as forecast_for = date(A + 1 day). A must be at most MAX_STALE_H old, else the
point is "no data". Each point carries data_until = A.

Live inputs, matched to the training features:
  pm25_mean/max, pm25_lag2, pm25_7d  CPCB station hourly PM2.5 via OpenAQ v3
        (same 7 CAAQMS stations as data/cpcb/, same QC, >= 18 valid hours
        per 24 h block, else "no data" -- never guessed)
  fcst_tmean/tmin/dew/wind/precip    ECMWF IFS 0.25 deg previous_day1 for
        today's IST date from the Open-Meteo Previous Runs API -- the same
        source and definition as training
  blh_mean/blh_min/wind_today        PREVIOUS 24 h block from the Open-Meteo
        forecast API (past_days). SOURCE SWAP: training used ERA5 reanalysis,
        which lags ~5 days, so it is unavailable live. Same variables, units
        and lag; different model. Noted in docs/LOG.md.
  ventilation, doy_sin/cos           derived exactly as in training

Usage (needs OPENAQ_API_KEY in the environment):
    python src/predict_live.py [--out web/api/forecast.json]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_daily_aqi as T  # noqa: E402
from fetch_openmeteo import PREVIOUS_RUNS_URL, get_json  # noqa: E402  (truststore-aware)

try:  # laptop AV inspects HTTPS; use the OS trust store like the other fetchers
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPENAQ = "https://api.openaq.org/v3"
MAX_STALE_H = 12         # latest hourly value must be at most this old
MIN_HOURS = 18           # CPCB daily-mean rule, per 24 h block

# OpenAQ v3 location for each point's CPCB station (see DATA_SOURCES.md).
LOCATIONS = {
    "delhi_safdarjung": (5634, "Lodhi Road, New Delhi - IMD", "site_109"),
    "delhi_palam": (5650, "IGI Airport (T3), Delhi - IMD", "site_106"),
    "gurugram": (301, "Vikas Sadan, Gurugram - HSPCB", "site_146"),
    "noida": (6988, "Sector-116, Noida - UPPCB", "site_5122"),
    "ghaziabad": (10919, "Sanjay Nagar, Ghaziabad - UPPCB", "site_5081"),
    "faridabad": (10920, "New Industrial Town, Faridabad - HSPCB", "site_5340"),
    "greater_noida": (6978, "Knowledge Park - III, Greater Noida - UPPCB", "site_1541"),
}


def openaq_get(session: requests.Session, path: str, **params) -> dict:
    for i in range(6):
        r = session.get(OPENAQ + path, params=params, timeout=90)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 * (i + 1))
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()
    return {}


def station_hours(session, loc_id: int, t_end: pd.Timestamp) -> tuple[pd.Series, str]:
    """Hourly PM2.5 (IST, naive, hour-start labels) for the last 8 days, same QC as data/cpcb."""
    loc = openaq_get(session, f"/locations/{loc_id}")["results"][0]
    sensors = [s for s in loc["sensors"] if s["parameter"]["name"] == "pm25"]
    if not sensors:
        return pd.Series(dtype=float), loc["name"]
    # newest sensor = the one CPCB currently reports through
    sensors.sort(key=lambda s: s["id"], reverse=True)
    start = (t_end - pd.Timedelta(days=8)).tz_localize(IST).tz_convert("UTC")
    end = t_end.tz_localize(IST).tz_convert("UTC")
    rows = []
    for s in sensors[:2]:
        page = 1
        while True:
            d = openaq_get(session, f"/sensors/{s['id']}/hours",
                           datetime_from=start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                           datetime_to=end.strftime("%Y-%m-%dT%H:%M:%SZ"), limit=1000, page=page)
            res = d.get("results", [])
            rows += [(r["period"]["datetimeFrom"]["utc"], r["value"]) for r in res]
            time.sleep(1.1)
            if len(res) < 1000:
                break
            page += 1
        if rows:
            break
    if not rows:
        return pd.Series(dtype=float), loc["name"]
    df = pd.DataFrame(rows, columns=["utc", "pm2_5"])
    df["time"] = pd.to_datetime(df["utc"], utc=True).dt.tz_convert(IST).dt.tz_localize(None)
    df = df.drop_duplicates("time").sort_values("time")
    df = df[(df.pm2_5 > 0) & (df.pm2_5 < 1000)]
    run = (df.pm2_5.diff() != 0).cumsum()
    df = df[df.groupby(run).pm2_5.transform("size") < 6]   # flatline QC (>= 6 identical hours)
    return df.set_index("time")["pm2_5"], loc["name"]


def block(series: pd.Series, t_end: pd.Timestamp, k: int) -> pd.Series:
    """Values in the k-th 24 h block before t_end: (t_end - 24(k+1) h, t_end - 24k h]."""
    hi = t_end - pd.Timedelta(hours=24 * k)
    lo = hi - pd.Timedelta(hours=24)
    return series[(series.index > lo - pd.Timedelta(hours=1)) & (series.index <= hi - pd.Timedelta(hours=1))]


def block_mean(series, t_end, k):
    b = block(series, t_end, k)
    return (float(b.mean()), float(b.max())) if b.count() >= MIN_HOURS else (np.nan, np.nan)


def weather_features(lat: float, lon: float, t_end: pd.Timestamp) -> dict:
    today = t_end.strftime("%Y-%m-%d")
    names = ["temperature_2m", "dew_point_2m", "wind_speed_10m", "precipitation"]
    p = get_json(PREVIOUS_RUNS_URL, {
        "latitude": lat, "longitude": lon, "models": "ecmwf_ifs025",
        "hourly": ",".join(f"{v}_previous_day1" for v in names),
        "past_days": 1, "forecast_days": 1, "timezone": "Asia/Kolkata"})
    w = pd.DataFrame(p["hourly"])
    w = w[w["time"].str.startswith(today)]
    f = get_json(FORECAST_URL, {
        "latitude": lat, "longitude": lon, "hourly": "boundary_layer_height,wind_speed_10m",
        "past_days": 3, "forecast_days": 1, "timezone": "Asia/Kolkata"})
    h = pd.DataFrame(f["hourly"])
    h["time"] = pd.to_datetime(h["time"])
    prev = block(h.set_index("time"), t_end, 1)   # previous 24 h block (lag 1, as in training)
    out = {
        "fcst_tmean": w["temperature_2m_previous_day1"].mean(),
        "fcst_tmin": w["temperature_2m_previous_day1"].min(),
        "fcst_dew": w["dew_point_2m_previous_day1"].mean(),
        "fcst_wind": w["wind_speed_10m_previous_day1"].mean(),
        "fcst_precip": w["precipitation_previous_day1"].sum(min_count=1),
        "blh_mean": prev["boundary_layer_height"].mean(),
        "blh_min": prev["boundary_layer_height"].min(),
        "wind_today": prev["wind_speed_10m"].mean(),
    }
    out["ventilation"] = out["wind_today"] * out["blh_mean"]
    return {k: (float(v) if pd.notna(v) else np.nan) for k, v in out.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "web" / "api" / "forecast.json"))
    ap.add_argument("--min-hours", type=int, default=18,
                    help="valid hours needed per 24 h block (CPCB rule: 18). Lower values are "
                         "disclosed in truth_note; use only to bridge feed gaps.")
    args = ap.parse_args()
    global MIN_HOURS
    MIN_HOURS = max(1, min(24, args.min_hours))
    key = os.environ.get("OPENAQ_API_KEY")
    if not key:
        raise SystemExit("OPENAQ_API_KEY is not set.")
    import lightgbm as lgb

    now = dt.datetime.now(IST).replace(second=0, microsecond=0)
    t_now = pd.Timestamp(now.replace(tzinfo=None)).floor("h")
    cfg = yaml.safe_load((ROOT / "configs" / "train_low_vram.yaml").read_text(encoding="utf-8"))["mos"]
    points = yaml.safe_load((ROOT / "configs" / "delhi_ncr.yaml").read_text(encoding="utf-8"))["points"]
    s = requests.Session()
    s.headers["X-API-Key"] = key

    out_points = []
    for p in points:
        pid = p["name"]
        rec = {"id": pid, "name": p["label"], "station": LOCATIONS[pid][1] + f" (CPCB {LOCATIONS[pid][2]})",
               "status": "no data", "today_aqi": None, "today_category": None,
               "tomorrow_aqi": None, "tomorrow_category": None, "alert": None,
               "data_until": None, "forecast_for": None}
        try:
            pm, _name = station_hours(s, LOCATIONS[pid][0], t_now)
        except requests.RequestException as e:
            print(f"{pid}: OpenAQ error {e}")
            out_points.append(rec)
            continue
        if not len(pm):
            print(f"{pid}: no data (no values in the last 8 days)")
            out_points.append(rec)
            continue
        t_end = pm.index.max() + pd.Timedelta(hours=1)          # anchor A
        rec["data_until"] = t_end.strftime("%Y-%m-%dT%H:%M+05:30")
        fresh = (t_now - t_end) <= pd.Timedelta(hours=MAX_STALE_H)
        today_mean, today_max = block_mean(pm, t_end, 0)
        if not fresh or np.isnan(today_mean):
            print(f"{pid}: no data (data until {t_end}, fresh={fresh}, "
                  f"valid hours in its last 24 h={block(pm, t_end, 0).count()})")
            out_points.append(rec)
            continue
        forecast_for_p = (t_end + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        rec["forecast_for"] = forecast_for_p
        aqi, cat = T.pm25_to_aqi(today_mean)
        rec.update(today_aqi=int(round(aqi)), today_category=cat)

        lag2 = block_mean(pm, t_end, 1)[0]
        means7 = [block_mean(pm, t_end, k)[0] for k in range(7)]
        feats = {"pm25_mean": today_mean, "pm25_max": today_max,
                 **weather_features(p["lat"], p["lon"], t_end),
                 "pm25_lag2": lag2,
                 "pm25_7d": float(np.mean(means7)) if not np.isnan(means7).any() else np.nan}
        doy = t_end.dayofyear
        feats["doy_sin"], feats["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)

        df, truth = T.daily_frame(pid)
        if truth != "CPCB-measured":
            print(f"{pid}: training truth is {truth}; skipping")
            out_points.append(rec)
            continue
        y = df["target"] - df["pm25_mean"]
        X = df.drop(columns=["date", "target", "target_date"])
        missing = set(X.columns) - set(feats)
        if missing:
            raise SystemExit(f"Live features missing for {pid}: {sorted(missing)} (trainer changed?)")
        params = dict(objective="regression", learning_rate=cfg["learning_rate"],
                      num_leaves=cfg["num_leaves"], feature_fraction=0.9, bagging_fraction=0.9,
                      bagging_freq=1, verbose=-1, seed=42)
        m, n_iter, _ = T.fit_model(lgb, params, X, y, df["date"], cfg, False)
        xl = pd.DataFrame([feats])[list(X.columns)]
        pred = max(0.0, today_mean + float(m.predict(xl, num_iteration=n_iter)[0]))
        taqi, tcat = T.pm25_to_aqi(pred)
        rec.update(status="ok", tomorrow_aqi=int(round(taqi)), tomorrow_category=tcat)
        if taqi > 300:
            rec["alert"] = (f"{tcat} air forecast for {p['label']} on {forecast_for_p} "
                            f"(AQI {int(round(taqi))}). Limit time outdoors; children, older people "
                            f"and anyone with heart or lung conditions should avoid outdoor exertion.")
        print(f"{pid}: today {rec['today_aqi']} {cat} -> tomorrow {rec['tomorrow_aqi']} {tcat}"
              + (" ALERT" if rec["alert"] else ""))
        out_points.append(rec)

    fors = [r["forecast_for"] for r in out_points if r["forecast_for"]]
    data = {
        "version": 1,
        "issued": now.isoformat(timespec="minutes"),
        # most common per-point date; null when no point has data
        "forecast_for": max(set(fors), key=fors.count) if fors else None,
        "truth_note": ("Experimental. Today = CPCB measured PM2.5, last 24 h (via OpenAQ). "
                       "Tomorrow = model forecast of the next 24 h mean PM2.5, PM2.5 sub-index only "
                       "(official city AQI also uses PM10 and many stations). Only modestly better than "
                       "'tomorrow = today' in a Dec 2024 test. Not a health service."
                       + ("" if MIN_HOURS >= 18 else
                          f" This run accepted {MIN_HOURS} of 24 valid hours per day "
                          "(CPCB rule: 18) to bridge a data-feed gap.")),
        "points": out_points,
    }
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {outp}")


if __name__ == "__main__":
    main()
