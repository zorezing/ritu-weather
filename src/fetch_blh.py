"""Fetch ERA5 boundary layer height (BLH) for all NCR points.

BLH is not available in Open-Meteo Previous Runs, so it comes
from the Archive (ERA5) API. Writes data/openmeteo/blh_<point>.csv.gz
(time, boundary_layer_height, hourly IST) used by the daily
AQI trainers as LAGGED (previous-day) features only.

Usage:
    python src/fetch_blh.py --start 2024-01-01 --end 2024-12-31
    python src/fetch_blh.py --points delhi_safdarjung
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_openmeteo import (  # noqa: E402
    ARCHIVE_URL, OUT_DIR, TIMEZONE, already_complete, get_json,
    load_points, month_chunks)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2024-12-31")
    ap.add_argument("--points", nargs="*", default=None)
    args = ap.parse_args()
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for point in load_points(args.points):
        path = OUT_DIR / f"blh_{point['name']}.csv.gz"
        if already_complete(path, start, end):
            print(f"skip {path.name}: already complete")
            continue
        frames = []
        for cs, ce in month_chunks(start, end):
            payload = get_json(ARCHIVE_URL, {
                "latitude": point["lat"], "longitude": point["lon"],
                "hourly": "boundary_layer_height",
                "start_date": cs.strftime("%Y-%m-%d"),
                "end_date": ce.strftime("%Y-%m-%d"),
                "timezone": TIMEZONE})
            df = pd.DataFrame(payload["hourly"])
            df["time"] = pd.to_datetime(df["time"])
            frames.append(df)
            print(f"  blh {point['name']} {cs.date()}..{ce.date()}: "
                  f"{len(frames[-1])} rows")
        df = pd.concat(frames).drop_duplicates("time").sort_values("time")
        df.to_csv(path, index=False, compression="gzip")
        print(f"wrote {path} ({len(df)} rows)")


if __name__ == "__main__":
    main()
