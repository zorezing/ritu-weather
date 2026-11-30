"""Bare-minimum daily Tmax/Tmin MOS trained directly against IMD.

Why: hourly MOS trained on ERA5 inherits ERA5's offset vs IMD
(Dec 2024 Tmax bias about -1.1 C), so its corrected Tmax scored
WORSE than raw against IMD daily truth (GFS 1.42 -> 3.12 C MAE).
This script trains small daily models whose target is the IMD
gridded daily Tmax/Tmin itself (residual over the raw model's
daily aggregate), removing the middleman.

Scope (bare minimum): Safdarjung only, +24 h, GFS + ECMWF,
Tmax + Tmin = 4 models. Same chronological split as the hourly
MOS (train <2024-10-01, val Oct-Nov, test Dec 2024).

Usage:  python src/train_daily_imd.py
Outputs: outputs/daily_imd_scores.{csv,md}
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
POINT = "delhi_safdarjung"
MODELS = ["gfs_seamless", "ecmwf_ifs025"]
TRAIN_END, VAL_END = "2024-10-01", "2024-12-01"


def daily_frame(model: str) -> pd.DataFrame:
    prev = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"previous_runs_{POINT}.csv.gz", parse_dates=["time"])
    prev["date"] = prev["time"].dt.normalize()
    g = prev.groupby("date")
    daily = pd.DataFrame({
        "fcst_tmax": g[f"temperature_2m_previous_day1_{model}"].max(),
        "fcst_tmin": g[f"temperature_2m_previous_day1_{model}"].min(),
        "fcst_dew_mean": g[f"dew_point_2m_previous_day1_{model}"].mean(),
        "fcst_wind_mean": g[f"wind_speed_10m_previous_day1_{model}"].mean(),
        "fcst_precip_sum": g[f"precipitation_previous_day1_{model}"].sum(),
    }).reset_index()
    imd = pd.read_csv(ROOT / "data" / "imd" / f"imd_daily_{POINT}.csv",
                      parse_dates=["date"])[["date", "tmax", "tmin"]]
    df = daily.merge(imd, on="date").sort_values("date").reset_index(drop=True)
    df["persist_tmax"] = df["tmax"].shift(1)
    df["persist_tmin"] = df["tmin"].shift(1)
    doy = df["date"].dt.dayofyear
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    return df.dropna().reset_index(drop=True)


def metrics(pred, truth) -> dict:
    err = np.asarray(pred) - np.asarray(truth)
    return {"mae": float(np.abs(err).mean()),
            "rmse": float(np.sqrt((err ** 2).mean())),
            "bias": float(err.mean())}


def main() -> None:
    import lightgbm as lgb

    cfg = yaml.safe_load((ROOT / "configs" / "train_low_vram.yaml").read_text())["mos"]
    rows = []
    for model in MODELS:
        df = daily_frame(model)
        for target, fcst_col, persist_col in [
                ("tmax", "fcst_tmax", "persist_tmax"),
                ("tmin", "fcst_tmin", "persist_tmin")]:
            y = df[target] - df[fcst_col]  # residual over raw daily forecast
            X = df.drop(columns=["date", "tmax", "tmin"])
            train = df["date"] < TRAIN_END
            val = (df["date"] >= TRAIN_END) & (df["date"] < VAL_END)
            test = df["date"] >= VAL_END
            params = dict(objective="regression",
                          learning_rate=cfg["learning_rate"],
                          num_leaves=cfg["num_leaves"],
                          feature_fraction=0.9, bagging_fraction=0.9,
                          bagging_freq=1, verbose=-1, seed=42)
            m = lgb.train(params, lgb.Dataset(X[train], y[train]),
                          num_boost_round=cfg["n_estimators"],
                          valid_sets=[lgb.Dataset(X[val], y[val])],
                          callbacks=[lgb.early_stopping(cfg["early_stopping"],
                                                        verbose=False)])
            pred = df.loc[test, fcst_col].to_numpy() + m.predict(
                X[test], num_iteration=m.best_iteration)
            truth = df.loc[test, target].to_numpy()
            for name, p in [(f"daily_mos_{model}", pred),
                            (f"raw_{model}", df.loc[test, fcst_col].to_numpy()),
                            ("persistence", df.loc[test, persist_col].to_numpy())]:
                rows.append({"point": POINT, "variable": target, "model": name,
                             "lead_hours": 24, "period": "2024-12 (test)",
                             "n_days": int(test.sum()),
                             "best_iteration": int(m.best_iteration)
                             if name.startswith("daily_mos") else "",
                             **metrics(p, truth)})
            print(f"{model} {target}: trees={m.best_iteration}")

    out = pd.DataFrame(rows)
    out_path = ROOT / "outputs" / "daily_imd_scores.csv"
    out.to_csv(out_path, index=False)
    lines = [
        "# Daily Tmax/Tmin MOS trained directly on IMD (Dec 2024 test)",
        "",
        "Safdarjung, +24 h. Target = IMD gridded daily Tmax/Tmin",
        "(1-degree cell, Gate 0 fallback). Residual over each raw",
        "model's daily aggregate. Same split as hourly MOS.",
        "",
        "| variable | model | MAE (°C) | bias |",
        "|---|---|---|---|",
    ]
    for _, r in out.sort_values(["variable", "mae"]).iterrows():
        lines.append(f"| {r.variable} | {r.model} | {r.mae:.2f} | {r.bias:+.2f} |")
    lines += ["", "Caveats: 31 December days only; IMD gridded is a",
              "1-degree cell average, not the station reading.", ""]
    (ROOT / "outputs" / "daily_imd_scores.md").write_text("\n".join(lines))
    print(out[["variable", "model", "mae", "bias"]].to_string(index=False))


if __name__ == "__main__":
    main()
