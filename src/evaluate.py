"""Phase 0 raw-baseline scoring: raw GFS / raw ECMWF / persistence.

Scores fixed-lead forecasts (Previous Runs day1 = +24 h, day2 = +48 h)
against a truth series, by point, model, lead, variable and season
(see docs/EVALUATION.md). Persistence at lead L is the truth value L
hours before the valid time -- it uses only past information.

Truth source for this first table: Open-Meteo Archive (ERA5), flagged
INTERIM. Per Gate 0 in docs/PLAN_v2.md, headline skill must be measured
against IMD/CPCB observations; do not quote these numbers as Delhi
forecast skill until that truth is wired in.

Usage:
    python src/evaluate.py
    python src/evaluate.py --data-dir data/openmeteo --out-dir outputs

Outputs:
    outputs/phase0_raw_scores.csv   tidy metrics table
    outputs/phase0_raw_scores.md    human-readable summary + caveats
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
LEADS = {1: 24, 2: 48}  # previous_dayN -> lead hours
VARIABLES = [
    "temperature_2m",
    "dew_point_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "wind_direction_10m",
    "precipitation",
]
SEASON_BY_MONTH = {
    1: "winter", 2: "winter",
    3: "pre_monsoon", 4: "pre_monsoon", 5: "pre_monsoon",
    6: "monsoon", 7: "monsoon", 8: "monsoon", 9: "monsoon",
    10: "post_monsoon", 11: "post_monsoon", 12: "post_monsoon",
}


def load_points() -> list[dict]:
    return yaml.safe_load(CONFIG_PATH.read_text())["points"]


def season_of(times: pd.Series) -> pd.Series:
    return times.dt.month.map(SEASON_BY_MONTH)


def continuous_metrics(fcst: pd.Series, truth: pd.Series) -> dict:
    mask = fcst.notna() & truth.notna()
    if mask.sum() == 0:
        return {"n": 0, "mae": np.nan, "rmse": np.nan, "bias": np.nan}
    err = fcst[mask] - truth[mask]
    return {
        "n": int(mask.sum()),
        "mae": float(err.abs().mean()),
        "rmse": float(np.sqrt((err**2).mean())),
        "bias": float(err.mean()),
    }


def wind_direction_metrics(fcst: pd.Series, truth: pd.Series) -> dict:
    """Circular error for wind direction (degrees)."""
    mask = fcst.notna() & truth.notna()
    if mask.sum() == 0:
        return {"n": 0, "mae": np.nan, "rmse": np.nan, "bias": np.nan}
    err = (fcst[mask] - truth[mask] + 180) % 360 - 180
    return {
        "n": int(mask.sum()),
        "mae": float(err.abs().mean()),
        "rmse": float(np.sqrt((err**2).mean())),
        "bias": float(err.mean()),
    }


def rain_categorical(fcst: pd.Series, truth: pd.Series, threshold: float) -> dict:
    mask = fcst.notna() & truth.notna()
    f = fcst[mask] > threshold
    o = truth[mask] > threshold
    hits = int((f & o).sum())
    misses = int((~f & o).sum())
    false_alarms = int((f & ~o).sum())
    return {
        "threshold_mm": threshold,
        "hits": hits,
        "misses": misses,
        "false_alarms": false_alarms,
        "pod": hits / (hits + misses) if (hits + misses) else np.nan,
        "far": false_alarms / (hits + false_alarms) if (hits + false_alarms) else np.nan,
        "csi": hits / (hits + misses + false_alarms) if (hits + misses + false_alarms) else np.nan,
    }


def persistence(truth: pd.Series, lead_hours: int) -> pd.Series:
    """Forecast issued `lead_hours` before valid time, persisting last obs.

    persistence(t) = truth(t - lead). Uses only information available at
    issue time (t - lead), so it cannot leak future data.
    """
    return truth.shift(lead_hours)


def score_point(point: dict, data_dir: Path) -> list[dict]:
    prev = pd.read_csv(data_dir / f"previous_runs_{point['name']}.csv.gz",
                       parse_dates=["time"])
    arch = pd.read_csv(data_dir / f"archive_{point['name']}.csv.gz",
                       parse_dates=["time"])
    df = prev.merge(arch, on="time", how="inner", suffixes=("", "_truth"))
    df = df.sort_values("time").reset_index(drop=True)
    df["season"] = season_of(df["time"])

    rows: list[dict] = []
    for var in VARIABLES:
        truth = df[var]
        metric_fn = wind_direction_metrics if var == "wind_direction_10m" else continuous_metrics
        for day, lead in LEADS.items():
            candidates = {
                **{m: df.get(f"{var}_previous_day{day}_{m}") for m in MODELS},
                "persistence": persistence(truth, lead),
            }
            for model, fcst in candidates.items():
                if fcst is None:
                    continue
                for season in ["all", "winter", "pre_monsoon", "monsoon", "post_monsoon"]:
                    sel = slice(None) if season == "all" else df["season"] == season
                    m = metric_fn(fcst[sel], truth[sel])
                    row = {
                        "point": point["name"], "variable": var, "model": model,
                        "lead_hours": lead, "season": season, **m,
                    }
                    if var == "precipitation":
                        for thr in (0.5, 10.0):
                            cat = rain_categorical(fcst[sel], truth[sel], thr)
                            row.update({f"rain{thr}_{k}": v for k, v in cat.items()
                                        if k != "threshold_mm"})
                    rows.append(row)
    return rows


def headline_table(scores: pd.DataFrame) -> pd.DataFrame:
    """Safdarjung temperature MAE by model/lead/season -- the Gate 1 yardstick."""
    sub = scores[
        (scores["point"] == "delhi_safdarjung")
        & (scores["variable"] == "temperature_2m")
    ]
    return sub.pivot_table(index=["model", "lead_hours"], columns="season",
                           values="mae").round(2)


def df_to_markdown(df: pd.DataFrame) -> str:
    """Minimal Markdown table (avoids the optional `tabulate` dependency)."""
    flat = df.reset_index()
    header = "| " + " | ".join(str(c) for c in flat.columns) + " |"
    sep = "| " + " | ".join("---" for _ in flat.columns) + " |"
    rows = [
        "| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |"
        for row in flat.itertuples(index=False)
    ]
    return "\n".join([header, sep, *rows])


def write_markdown(scores: pd.DataFrame, out_path: Path, period: str) -> None:
    head = headline_table(scores)
    lines = [
        "# Phase 0 — Raw baseline scores (INTERIM truth)",
        "",
        f"Period: {period}. Leads: +24 h / +48 h (Previous Runs day1/day2).",
        "Truth: Open-Meteo Archive (ERA5) — **interim plumbing truth only**.",
        "Gate 0 is still open: headline skill must be re-scored against",
        "IMD/CPCB observations before any number here is quoted as Delhi",
        "forecast skill (docs/PLAN_v2.md, docs/EVALUATION.md).",
        "",
        "## Headline: Delhi Safdarjung temperature_2m MAE (°C)",
        "",
        df_to_markdown(head),
        "",
        "Full tidy table: `phase0_raw_scores.csv` "
        "(point × variable × model × lead × season; rain rows also carry",
        "POD/FAR/CSI at >0.5 mm and >10 mm hourly thresholds).",
        "",
        "Baselines: raw GFS (`gfs_seamless`), raw ECMWF (`ecmwf_ifs025`),",
        "persistence (truth at issue time). Weather data by",
        "Open-Meteo.com (CC BY 4.0), non-commercial free tier.",
        "",
    ]
    out_path.write_text("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "openmeteo"))
    ap.add_argument("--out-dir", default=str(ROOT / "outputs"))
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict] = []
    period = "unknown"
    for point in load_points():
        rows = score_point(point, data_dir)
        all_rows.extend(rows)
        print(f"scored {point['name']}: {len(rows)} metric rows")
        arch = pd.read_csv(data_dir / f"archive_{point['name']}.csv.gz",
                           parse_dates=["time"], usecols=["time"])
        period = f"{arch['time'].min().date()} to {arch['time'].max().date()}"

    scores = pd.DataFrame(all_rows)
    csv_path = out_dir / "phase0_raw_scores.csv"
    scores.to_csv(csv_path, index=False)
    md_path = out_dir / "phase0_raw_scores.md"
    write_markdown(scores, md_path, period)
    print(f"wrote {csv_path} ({len(scores)} rows)")
    print(f"wrote {md_path}")
    print(headline_table(scores).to_string())


if __name__ == "__main__":
    main()
