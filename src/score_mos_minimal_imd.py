"""Score the bare-minimum MOS models against IMD daily truth (Dec 2024 test).

Bare-minimum scope only (user preference 2026-11-30): Safdarjung
temperature_2m, +24 h, GFS + ECMWF residual MOS models already trained
in the --minimal run. No new training.

Hourly MOS predictions (raw + learned residual correction, exactly as
training/train_mos.py predicts) for the held-out test period
(>= 2024-12-01) are aggregated to local-calendar daily Tmax/Tmin and
scored against IMD gridded daily Tmax/Tmin (1 deg cell, Gate 0 fallback
truth — see src/score_imd_daily.py caveats). Raw GFS/ECMWF aggregated
the same way and IMD persistence (previous day's IMD value) are shown
for the same December days, so the comparison is like-for-like.

This answers: does the ERA5-interim MOS improvement (Dec 2024:
GFS temp MAE 3.77 -> 2.10, ECMWF 0.67 -> 0.63) hold against IMD
fallback truth, especially for Tmin where raw GFS bias was +6.1 C
over the full year?

Usage:
    python src/score_mos_minimal_imd.py

Outputs:
    outputs/mos_minimal_imd_daily_scores.csv
    outputs/mos_minimal_imd_daily_scores.md
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"
TEST_START = "2024-12-01"
POINT_NAME = "delhi_safdarjung"
MODELS = ["gfs_seamless", "ecmwf_ifs025"]


def metrics(fcst: pd.Series, truth: pd.Series) -> dict:
    mask = fcst.notna() & truth.notna()
    err = fcst[mask] - truth[mask]
    return {"n_days": int(mask.sum()),
            "mae": float(err.abs().mean()),
            "rmse": float(np.sqrt((err ** 2).mean())),
            "bias": float(err.mean())}


def main() -> None:
    import lightgbm as lgb
    from training.train_mos import build_frame

    points = {p["name"]: p for p in yaml.safe_load(CONFIG_PATH.read_text())["points"]}
    point = points[POINT_NAME]
    imd = pd.read_csv(ROOT / "data" / "imd" / f"imd_daily_{POINT_NAME}.csv",
                      parse_dates=["date"])

    daily = pd.DataFrame({"date": pd.date_range(TEST_START, "2024-12-31", freq="D")})
    for model in MODELS:
        df = build_frame(point, "temperature_2m", 24, model)
        test = df[df["time"] >= TEST_START].copy()
        booster = lgb.Booster(model_file=str(
            ROOT / "models" / f"mos-{POINT_NAME}-temperature_2m-24h-{model}.txt"))
        X = test.drop(columns=["time", "truth", "raw"])
        test["mos"] = test["raw"].to_numpy() + booster.predict(X)
        test["date"] = test["time"].dt.normalize()
        agg = test.groupby("date").agg(
            mos_tmax=("mos", "max"), mos_tmin=("mos", "min"),
            raw_tmax=("raw", "max"), raw_tmin=("raw", "min"),
            n_hours=("mos", "size")).reset_index()
        agg = agg.rename(columns={
            "mos_tmax": f"tmax_mos_{model}", "mos_tmin": f"tmin_mos_{model}",
            "raw_tmax": f"tmax_raw_{model}", "raw_tmin": f"tmin_raw_{model}",
            "n_hours": f"n_hours_{model}"})
        daily = daily.merge(agg, on="date", how="left")

    df = daily.merge(imd[["date", "tmax", "tmin"]], on="date", how="inner")
    # Persistence needs the day before the test window too.
    imd_sorted = imd.sort_values("date")
    prev = imd_sorted.set_index("date")[["tmax", "tmin"]].shift(1)
    df["tmax_persistence"] = df["date"].map(prev["tmax"])
    df["tmin_persistence"] = df["date"].map(prev["tmin"])

    rows = []
    for var in ("tmax", "tmin"):
        truth = df[var]
        candidates = {
            **{f"mos_{m}": df[f"{var}_mos_{m}"] for m in MODELS},
            **{f"raw_{m}": df[f"{var}_raw_{m}"] for m in MODELS},
            "persistence": df[f"{var}_persistence"],
        }
        for name, fcst in candidates.items():
            rows.append({"point": POINT_NAME, "variable": var, "model": name,
                         "lead_hours": 24, "period": "2024-12 (test)",
                         **metrics(fcst, truth)})
    scores = pd.DataFrame(rows)
    out_dir = ROOT / "outputs"
    out_dir.mkdir(exist_ok=True)
    scores.to_csv(out_dir / "mos_minimal_imd_daily_scores.csv", index=False)

    pivot = scores.pivot_table(index=["variable", "model"], values="mae").round(2)
    lines = [
        "# Bare-minimum MOS — daily scores vs IMD gridded truth (Dec 2024 test)",
        "",
        "Safdarjung temperature MOS (+24 h, residual LightGBM, --minimal run)",
        "aggregated hourly -> daily Tmax/Tmin, scored against IMD gridded",
        "daily Tmax/Tmin (1 deg cell, Gate 0 fallback). Test period only:",
        "2024-12-01..31 (31 days), the same held-out split the MOS models",
        "were scored on vs ERA5-interim. No new training was run.",
        "",
        "## MAE (degC) — lower is better",
        "",
        "| variable | model | mae |",
        "| --- | --- | --- |",
    ]
    for (var, model), mae in pivot["mae"].items():
        lines.append(f"| {var} | {model} | {mae:.2f} |")
    lines += [
        "",
        "Full metrics (RMSE, bias, n_days): `mos_minimal_imd_daily_scores.csv`.",
        "Caveats: IMD gridded temp is a 1-degree cell average, not the",
        "Safdarjung station reading; 31 December days only (post-monsoon/",
        "winter onset) — do not quote as annual skill. Forecasts by",
        "Open-Meteo.com (CC BY 4.0), non-commercial free tier; IMD via imdlib.",
        "",
    ]
    (out_dir / "mos_minimal_imd_daily_scores.md").write_text("\n".join(lines), encoding="utf-8")
    print(scores.to_string(index=False))
    print("\nHours per day (should be 24):")
    print(df[[c for c in df.columns if c.startswith("n_hours")]].describe().to_string())


if __name__ == "__main__":
    main()
