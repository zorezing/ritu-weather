"""Score daily aggregates of raw forecasts against IMD gridded truth.

Gate 0 fallback verification (docs/PLAN_v2.md): hourly Previous Runs
forecasts (day1 = +24 h, day2 = +48 h) are aggregated to local-calendar
daily Tmax / Tmin / rain-sum and scored against IMD gridded daily
Tmax/Tmin (1 deg) and rainfall (0.25 deg) at the nearest grid cell.
Persistence = previous day's IMD value.

Caveats: IMD gridded temperature is a 1-degree cell average, not the
Safdarjung station reading; daily aggregation hides diurnal timing
errors. This is a fallback truth until IMD station data is obtained.

Usage:
    python src/score_imd_daily.py

Outputs:
    outputs/phase0_imd_daily_scores.csv
    outputs/phase0_imd_daily_scores.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"
MODELS = ["gfs_seamless", "ecmwf_ifs025"]
LEADS = {1: 24, 2: 48}
SEASON_BY_MONTH = {
    1: "winter", 2: "winter", 3: "pre_monsoon", 4: "pre_monsoon",
    5: "pre_monsoon", 6: "monsoon", 7: "monsoon", 8: "monsoon",
    9: "monsoon", 10: "post_monsoon", 11: "post_monsoon", 12: "post_monsoon",
}


def load_points() -> list[dict]:
    return yaml.safe_load(CONFIG_PATH.read_text())["points"]


def metrics(fcst: pd.Series, truth: pd.Series) -> dict:
    mask = fcst.notna() & truth.notna()
    if mask.sum() == 0:
        return {"n": 0, "mae": np.nan, "rmse": np.nan, "bias": np.nan}
    err = fcst[mask] - truth[mask]
    return {"n": int(mask.sum()), "mae": float(err.abs().mean()),
            "rmse": float(np.sqrt((err**2).mean())), "bias": float(err.mean())}


def rain_cat(fcst: pd.Series, truth: pd.Series, thr: float) -> dict:
    mask = fcst.notna() & truth.notna()
    f, o = fcst[mask] > thr, truth[mask] > thr
    hits, misses, fa = int((f & o).sum()), int((~f & o).sum()), int((f & ~o).sum())
    return {
        f"rain{thr}_pod": hits / (hits + misses) if hits + misses else np.nan,
        f"rain{thr}_far": fa / (hits + fa) if hits + fa else np.nan,
        f"rain{thr}_csi": hits / (hits + misses + fa) if hits + misses + fa else np.nan,
    }


def score_point(point: dict, om_dir: Path, imd_dir: Path) -> list[dict]:
    prev = pd.read_csv(om_dir / f"previous_runs_{point['name']}.csv.gz",
                       parse_dates=["time"])
    imd = pd.read_csv(imd_dir / f"imd_daily_{point['name']}.csv",
                      parse_dates=["date"])
    prev["date"] = prev["time"].dt.normalize()

    daily = pd.DataFrame({"date": sorted(prev["date"].unique())})
    for day in LEADS:
        for model in MODELS:
            t = prev.groupby("date")[f"temperature_2m_previous_day{day}_{model}"]
            daily[f"tmax_d{day}_{model}"] = t.max().values
            daily[f"tmin_d{day}_{model}"] = t.min().values
            r = prev.groupby("date")[f"precipitation_previous_day{day}_{model}"]
            daily[f"rain_d{day}_{model}"] = r.sum().values

    df = daily.merge(imd, on="date", how="inner").sort_values("date")
    df["season"] = df["date"].dt.month.map(SEASON_BY_MONTH)

    rows = []
    targets = [("tmax", "tmax"), ("tmin", "tmin"), ("rain", "rain")]
    for fcst_prefix, truth_col in targets:
        truth = df[truth_col]
        for day, lead in LEADS.items():
            candidates = {
                **{m: df[f"{fcst_prefix}_d{day}_{m}"] for m in MODELS},
                "persistence": truth.shift(day),
            }
            for model, fcst in candidates.items():
                for season in ["all", "winter", "pre_monsoon", "monsoon", "post_monsoon"]:
                    sel = slice(None) if season == "all" else df["season"] == season
                    row = {"point": point["name"], "variable": truth_col,
                           "model": model, "lead_hours": lead, "season": season,
                           **metrics(fcst[sel], truth[sel])}
                    if truth_col == "rain":
                        for thr in (0.5, 10.0):
                            row.update(rain_cat(fcst[sel], truth[sel], thr))
                    rows.append(row)
    return rows


def df_to_markdown(df: pd.DataFrame) -> str:
    flat = df.reset_index()
    header = "| " + " | ".join(str(c) for c in flat.columns) + " |"
    sep = "| " + " | ".join("---" for _ in flat.columns) + " |"
    rows = ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |"
            for r in flat.itertuples(index=False)]
    return "\n".join([header, sep, *rows])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--om-dir", default=str(ROOT / "data" / "openmeteo"))
    ap.add_argument("--imd-dir", default=str(ROOT / "data" / "imd"))
    ap.add_argument("--out-dir", default=str(ROOT / "outputs"))
    args = ap.parse_args()

    all_rows = []
    for point in load_points():
        all_rows.extend(score_point(point, Path(args.om_dir), Path(args.imd_dir)))
        print(f"scored {point['name']}")

    scores = pd.DataFrame(all_rows)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scores.to_csv(out_dir / "phase0_imd_daily_scores.csv", index=False)

    head = scores[(scores.point == "delhi_safdarjung") & (scores.season == "all")]
    pivot = head.pivot_table(index=["variable", "model"], columns="lead_hours",
                             values="mae").round(2)
    md = [
        "# Phase 0 — Daily scores vs IMD gridded truth (Gate 0 fallback)",
        "",
        "Daily Tmax/Tmin/rain-sum from hourly Previous Runs forecasts",
        "(day1 = +24 h, day2 = +48 h) scored against IMD gridded daily",
        "Tmax/Tmin (1 deg) and rainfall (0.25 deg), nearest grid cell.",
        "Persistence = previous day's IMD value. IMD gridded temperature",
        "is a 1-degree cell average, not a station reading — treat as",
        "fallback truth until IMD station data is obtained.",
        "",
        "## Delhi Safdarjung cell — MAE by variable/model/lead (all seasons)",
        "",
        df_to_markdown(pivot),
        "",
        "Full table: `phase0_imd_daily_scores.csv`. IMD data via imdlib",
        "from https://imdpune.gov.in/ ; forecasts by Open-Meteo.com",
        "(CC BY 4.0), non-commercial free tier.",
        "",
    ]
    (out_dir / "phase0_imd_daily_scores.md").write_text("\n".join(md))
    print(pivot.to_string())


if __name__ == "__main__":
    main()
