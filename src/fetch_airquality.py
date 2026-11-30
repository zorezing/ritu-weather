"""Fetch CAMS air-quality (PM2.5/PM10) via the Open-Meteo Air Quality API.

Pollution predictors + INTERIM target only. CAMS is a modelled
analysis, NOT a measurement -- never present it as CPCB truth
(docs/PLAN_v2.md Gate 0). Measured CPCB PM2.5 remains the headline
truth; `src/fetch_cpcb.py` is the path for that (CPCB endpoints were
unreachable from the dev VM on 2026-11-30 -- retry from an India
network, e.g. a laptop).

Usage:
    python src/fetch_airquality.py --start 2024-01-01 --end 2024-12-31

Output (gitignored under data/airquality/):
    cams_<point>.csv.gz   time, pm2_5, pm10  (hourly, Asia/Kolkata)

Air-quality data by Open-Meteo.com (CC BY 4.0), non-commercial free
tier; underlying model: Copernicus Atmosphere Monitoring Service.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd
import requests
import yaml

# See fetch_openmeteo.py: use the OS trust store when available so
# antivirus SSL inspection on Windows laptops doesn't break fetches.
try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"
OUT_DIR = ROOT / "data" / "airquality"
API = "https://air-quality-api.open-meteo.com/v1/air-quality"
VARIABLES = ["pm2_5", "pm10"]


def load_points(only: list[str] | None = None) -> list[dict]:
    points = yaml.safe_load(CONFIG_PATH.read_text())["points"]
    if only:
        points = [p for p in points if p["name"] in only]
    return points


def fetch_point(point: dict, start: str, end: str) -> pd.DataFrame:
    frames = []
    for chunk_start in pd.date_range(start, end, freq="MS"):
        chunk_end = min(chunk_start + pd.offsets.MonthEnd(0), pd.Timestamp(end))
        params = {
            "latitude": point["lat"], "longitude": point["lon"],
            "hourly": ",".join(VARIABLES),
            "start_date": chunk_start.strftime("%Y-%m-%d"),
            "end_date": chunk_end.strftime("%Y-%m-%d"),
            "timezone": "Asia/Kolkata",
        }
        for attempt in range(6):
            try:
                r = requests.get(API, params=params, timeout=60)
                r.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 5:
                    raise
                time.sleep(5 * (attempt + 1))
        hourly = r.json()["hourly"]
        frames.append(pd.DataFrame(hourly))
    df = pd.concat(frames, ignore_index=True)
    df["time"] = pd.to_datetime(df["time"])
    return df.drop_duplicates("time").sort_values("time").reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2024-12-31")
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--points", nargs="*", default=None,
                    help="Point names from configs/delhi_ncr.yaml (default: all)")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for point in load_points(args.points):
        path = out_dir / f"cams_{point['name']}.csv.gz"
        if path.exists():
            existing = pd.read_csv(path, usecols=["time"])
            expected = ((pd.Timestamp(args.end) - pd.Timestamp(args.start)).days + 1) * 24
            if len(existing) == expected:
                print(f"skip {path.name}: already complete")
                continue
        df = fetch_point(point, args.start, args.end)
        df.to_csv(path, index=False, compression="gzip")
        print(f"{point['name']}: {len(df)} rows -> {path}")


if __name__ == "__main__":
    main()
