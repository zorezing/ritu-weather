"""Fetch IMD gridded daily truth (rain 0.25 deg, Tmax/Tmin 1 deg) via imdlib.

Gate 0 fallback truth (docs/PLAN_v2.md): if IMD hourly station data is
not freely available, verify against IMD daily gridded + CPCB instead of
ERA5. This module downloads the IMD Pune gridded archive for the given
years and extracts the nearest grid cell for each config point.

Requires the optional `imdlib` package (pip install imdlib).

Usage:
    python src/fetch_imd.py --years 2024
    python src/fetch_imd.py --years 2024 2025

Output (gitignored under data/imd/):
    imd_daily_<point>.csv   date, tmax, tmin, rain  (nearest IMD grid cell)

IMD gridded data via https://imdpune.gov.in/ -- check IMD Data Supply
Portal terms per series before any commercial/public use.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"
OUT_DIR = ROOT / "data" / "imd"
VARIABLES = ["tmax", "tmin", "rain"]


def load_points() -> list[dict]:
    return yaml.safe_load(CONFIG_PATH.read_text())["points"]


def fetch_variable(var: str, years: list[int]) -> pd.DataFrame:
    import imdlib as imd

    frames = []
    for year in years:
        data = imd.load(var, year, year)
        ds = data.get_xarray()[var]
        for point in load_points():
            cell = ds.sel(lat=point["lat"], lon=point["lon"], method="nearest")
            s = cell.to_series().rename(var).reset_index()[["time", var]]
            s["point"] = point["name"]
            s["grid_lat"] = float(cell["lat"].values)
            s["grid_lon"] = float(cell["lon"].values)
            frames.append(s)
        print(f"{var} {year}: done")
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--years", nargs="+", type=int, default=[2024])
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    merged: dict[str, pd.DataFrame] = {}
    for var in VARIABLES:
        df = fetch_variable(var, args.years)
        df = df.rename(columns={"time": "date"})
        for point_name, group in df.groupby("point"):
            cols = ["date", var, "grid_lat", "grid_lon"]
            part = group[cols].rename(
                columns={"grid_lat": f"{var}_grid_lat", "grid_lon": f"{var}_grid_lon"})
            if point_name in merged:
                merged[point_name] = merged[point_name].merge(part, on="date", how="outer")
            else:
                merged[point_name] = part

    for point_name, df in merged.items():
        df = df.sort_values("date")
        path = out_dir / f"imd_daily_{point_name}.csv"
        df.to_csv(path, index=False)
        print(f"wrote {path} ({len(df)} rows, {df['date'].min()}..{df['date'].max()})")


if __name__ == "__main__":
    main()
