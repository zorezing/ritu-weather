"""Fetch Open-Meteo Previous Runs + Archive data for Delhi NCR points.

Phase 0 plumbing: what GFS/ECMWF forecast 24 h / 48 h before each valid
hour (Previous Runs API, ``_previous_day1`` / ``_previous_day2``), plus the
Archive (ERA5) series for the same hours as an *interim* truth.

IMPORTANT (Gate 0): ERA5 is NOT the headline truth for this project.
Headline verification must use IMD/CPCB observations (see
docs/EVALUATION.md). Archive data fetched here is for pipeline plumbing
and sanity checks until IMD gridded + CPCB truth are wired in.

Usage:
    python src/fetch_openmeteo.py --start 2024-01-01 --end 2024-12-31
    python src/fetch_openmeteo.py --start 2024-01-01 --end 2024-01-31 --points delhi_safdarjung

Output (gitignored under data/openmeteo/):
    previous_runs_<point>.csv.gz   wide: time + <var>_previous_day<1|2>_<model>
    archive_<point>.csv.gz         wide: time + <var>  (ERA5 interim truth)

Weather data by Open-Meteo.com (CC BY 4.0), non-commercial free tier.
"""

from __future__ import annotations

import argparse
import calendar
import sys
import time
from pathlib import Path

import pandas as pd
import requests
import yaml

# On Windows laptops with antivirus SSL inspection, requests' bundled
# CA store rejects the intercepted chain ("self-signed certificate in
# certificate chain"). If `truststore` is installed, use the OS trust
# store instead (which trusts the AV root cert). No-op elsewhere.
try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"
OUT_DIR = ROOT / "data" / "openmeteo"

PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

MODELS = ["gfs_seamless", "ecmwf_ifs025"]
# Previous Runs lead offsets: day1 = forecast issued 24 h before valid time.
LEAD_DAYS = [1, 2]
VARIABLES = [
    "temperature_2m",
    "dew_point_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "wind_direction_10m",
    "precipitation",
]
TIMEZONE = "Asia/Kolkata"


def load_points(only: list[str] | None) -> list[dict]:
    cfg = yaml.safe_load(CONFIG_PATH.read_text())
    points = cfg["points"]
    if only:
        points = [p for p in points if p["name"] in only]
        missing = set(only) - {p["name"] for p in points}
        if missing:
            raise SystemExit(f"Unknown point(s): {sorted(missing)}")
    return points


def month_chunks(start: pd.Timestamp, end: pd.Timestamp):
    """Yield (chunk_start, chunk_end) per calendar month, inclusive."""
    cur = start
    while cur <= end:
        last_day = calendar.monthrange(cur.year, cur.month)[1]
        chunk_end = min(pd.Timestamp(cur.year, cur.month, last_day), end)
        yield cur, chunk_end
        cur = chunk_end + pd.Timedelta(days=1)


def get_json(url: str, params: dict, retries: int = 8) -> dict:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, timeout=60)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # noqa: BLE001 - retry any transport/API error
            last_err = exc
            wait = 2**attempt
            print(f"  retry {attempt + 1}/{retries} after error: {exc} (wait {wait}s)",
                  file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"Failed after {retries} retries: {url} {params}") from last_err


def already_complete(path: Path, start: pd.Timestamp, end: pd.Timestamp) -> bool:
    """True if `path` already holds every hour in [start, end].

    Lets a crashed fetch resume: re-running skips finished points
    instead of refetching the whole year.
    """
    if not path.exists():
        return False
    try:
        times = pd.read_csv(path, usecols=["time"], parse_dates=["time"])["time"]
    except Exception:  # noqa: BLE001 - unreadable file -> refetch
        return False
    expected = ((end - start).days + 1) * 24
    return (len(times) == expected
            and times.min() == start
            and times.max() == end + pd.Timedelta(hours=23))


def hourly_frame(payload: dict) -> pd.DataFrame:
    hourly = payload.get("hourly", {})
    if "time" not in hourly:
        raise RuntimeError(f"No hourly data in response: {str(payload)[:300]}")
    df = pd.DataFrame(hourly)
    df["time"] = pd.to_datetime(df["time"])
    return df


def fetch_previous_runs(point: dict, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    hourly_vars = ",".join(
        f"{var}_previous_day{day}" for var in VARIABLES for day in LEAD_DAYS
    )
    frames = []
    for cs, ce in month_chunks(start, end):
        payload = get_json(PREVIOUS_RUNS_URL, {
            "latitude": point["lat"],
            "longitude": point["lon"],
            "hourly": hourly_vars,
            "models": ",".join(MODELS),
            "start_date": cs.strftime("%Y-%m-%d"),
            "end_date": ce.strftime("%Y-%m-%d"),
            "timezone": TIMEZONE,
        })
        frames.append(hourly_frame(payload))
        print(f"  previous_runs {point['name']} {cs.date()}..{ce.date()}: "
              f"{len(frames[-1])} rows")
    return pd.concat(frames, ignore_index=True).drop_duplicates("time").sort_values("time")


def fetch_archive(point: dict, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    frames = []
    for cs, ce in month_chunks(start, end):
        payload = get_json(ARCHIVE_URL, {
            "latitude": point["lat"],
            "longitude": point["lon"],
            "hourly": ",".join(VARIABLES),
            "start_date": cs.strftime("%Y-%m-%d"),
            "end_date": ce.strftime("%Y-%m-%d"),
            "timezone": TIMEZONE,
        })
        frames.append(hourly_frame(payload))
        print(f"  archive {point['name']} {cs.date()}..{ce.date()}: "
              f"{len(frames[-1])} rows")
    return pd.concat(frames, ignore_index=True).drop_duplicates("time").sort_values("time")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2024-12-31")
    ap.add_argument("--points", nargs="*", default=None,
                    help="Point names from configs/delhi_ncr.yaml (default: all)")
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    args = ap.parse_args()

    start = pd.Timestamp(args.start)
    end = pd.Timestamp(args.end)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    points = load_points(args.points)
    print(f"Fetching {len(points)} point(s), {start.date()}..{end.date()}, "
          f"models={MODELS}, leads={[d * 24 for d in LEAD_DAYS]}h")

    for point in points:
        prev_path = out_dir / f"previous_runs_{point['name']}.csv.gz"
        if already_complete(prev_path, start, end):
            print(f"skip {prev_path.name}: already complete")
        else:
            prev = fetch_previous_runs(point, start, end)
            prev.to_csv(prev_path, index=False, compression="gzip")
            print(f"wrote {prev_path} ({len(prev)} rows, {len(prev.columns)} cols)")

        arch_path = out_dir / f"archive_{point['name']}.csv.gz"
        if already_complete(arch_path, start, end):
            print(f"skip {arch_path.name}: already complete")
        else:
            arch = fetch_archive(point, start, end)
            arch.to_csv(arch_path, index=False, compression="gzip")
            print(f"wrote {arch_path} ({len(arch)} rows, {len(arch.columns)} cols)")

    print("Done. ERA5 archive = interim truth only; Gate 0 (IMD/CPCB truth) still open.")


if __name__ == "__main__":
    main()
