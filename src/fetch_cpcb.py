"""Fetch CPCB CAAQMS air-quality history for Delhi NCR via vayuayan.

Gate 0 truth source #2 (docs/PLAN_v2.md): measured PM2.5/PM10 from CPCB
stations, used to verify CAMS/Open-Meteo air-quality forecasts. Never
present CAMS modelled fields as measurements.

Requires the optional `vayuayan` package (pip install vayuayan).

Status 2026-11-30: station listing works, but CPCB historical
file-path endpoints timed out / refused connections from the dev VM
("CPCB file-path endpoints are unavailable"), so no 2024 city file was
downloaded yet. Retry from a network where airquality.cpcb.gov.in is
reachable; the CLI below is the exact command to re-run.

Usage:
    python src/fetch_cpcb.py --city Delhi --year 2024
    python src/fetch_cpcb.py --station-id site_301 --year 2024

Output (gitignored under data/cpcb/):
    <city>_aqi_<year>.csv  or  <station-id>_<year>.csv

CPCB data via data.gov.in / CPCB -- attribute CPCB per its terms.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "cpcb"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--city", default="Delhi")
    ap.add_argument("--station-id", default=None,
                    help="e.g. site_301 (Anand Vihar). Overrides --city.")
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.station_id:
        out = out_dir / f"{args.station_id}_{args.year}.csv"
        cmd = [sys.executable, "-m", "vayuayan", "station_data",
               "--station_id", args.station_id, "--year", str(args.year),
               "--path", str(out)]
    else:
        out = out_dir / f"{args.city.lower()}_aqi_{args.year}.csv"
        cmd = [sys.executable, "-m", "vayuayan", "city_data",
               "--city", args.city, "--year", str(args.year),
               "--path", str(out)]

    print("Running:", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    print(result.stdout[-2000:])
    if result.returncode != 0 or not out.exists():
        print(result.stderr[-2000:], file=sys.stderr)
        raise SystemExit(
            "CPCB download failed (endpoints may be unavailable from this "
            "network). Gate 0 CPCB truth remains open; retry later."
        )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
