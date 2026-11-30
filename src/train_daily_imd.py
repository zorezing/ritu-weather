"""Daily Tmax/Tmin MOS trained directly against IMD truth.

Why: hourly MOS trained on ERA5 inherits ERA5's offset vs IMD
(Dec 2024 Tmax bias about -1.1 C), so its corrected Tmax scored
WORSE than raw against IMD daily truth (GFS 1.42 -> 3.12 C MAE).
These daily models target the IMD gridded daily Tmax/Tmin
itself (residual over the raw model's daily aggregate),
removing the middleman.

Scope: all 7 NCR points, +24 h, GFS + ECMWF, Tmax + Tmin.
Two training variants, same val/test:
  - 2024only: train Jan-Sep 2024
  - 2023plus: train 2023 + Jan-Sep 2024 (2023 Open-Meteo
    Previous Runs has GFS but NO ECMWF day1 data, so ECMWF
    effectively stays 2024-only)
Val Oct-Nov 2024 (early stopping), test Dec 2024.

Usage:  python src/train_daily_imd.py
Outputs: outputs/daily_imd_scores.{csv,md}
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["gfs_seamless", "ecmwf_ifs025"]
TRAIN_END, VAL_END = "2024-10-01", "2024-12-01"
YEAR_DIRS = [("2024", ROOT / "data" / "openmeteo", ROOT / "data" / "imd"),
             ("2023", ROOT / "data" / "openmeteo_2023", ROOT / "data" / "imd_2023")]


def daily_frame(point: str, model: str, years: list[str]) -> pd.DataFrame:
    frames = []
    for year, prev_dir, imd_dir in YEAR_DIRS:
        if year not in years:
            continue
        prev_path = prev_dir / f"previous_runs_{point}.csv.gz"
        imd_path = imd_dir / f"imd_daily_{point}.csv"
        if not prev_path.exists() or not imd_path.exists():
            continue
        prev = pd.read_csv(prev_path, parse_dates=["time"])
        prev["date"] = prev["time"].dt.normalize()
        g = prev.groupby("date")
        # Temperature-only forecast features: 2023 Previous Runs
        # carries ONLY temperature_2m (dewpoint/wind/precip are
        # all null), so richer features would silently drop
        # every 2023 row via dropna.
        daily = pd.DataFrame({
            "fcst_tmax": g[f"temperature_2m_previous_day1_{model}"].max(),
            "fcst_tmin": g[f"temperature_2m_previous_day1_{model}"].min(),
            "fcst_tmean": g[f"temperature_2m_previous_day1_{model}"].mean(),
        }).reset_index()
        imd = pd.read_csv(imd_path, parse_dates=["date"])[["date", "tmax", "tmin"]]
        frames.append(daily.merge(imd, on="date"))
    df = pd.concat(frames).sort_values("date").reset_index(drop=True)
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
    points = [p["name"] for p in
              yaml.safe_load((ROOT / "configs" / "delhi_ncr.yaml").read_text())["points"]]
    rows = []
    for variant, years in [("2024only", ["2024"]), ("2023plus", ["2023", "2024"])]:
        for point in points:
            for model in MODELS:
                df = daily_frame(point, model, years)
                for target, fcst_col, persist_col in [
                        ("tmax", "fcst_tmax", "persist_tmax"),
                        ("tmin", "fcst_tmin", "persist_tmin")]:
                    y = df[target] - df[fcst_col]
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
                                  callbacks=[lgb.early_stopping(
                                      cfg["early_stopping"], verbose=False)])
                    pred = df.loc[test, fcst_col].to_numpy() + m.predict(
                        X[test], num_iteration=m.best_iteration)
                    truth = df.loc[test, target].to_numpy()
                    for name, p in [(f"daily_mos_{model}", pred),
                                    (f"raw_{model}",
                                     df.loc[test, fcst_col].to_numpy()),
                                    ("persistence",
                                     df.loc[test, persist_col].to_numpy())]:
                        rows.append({
                            "variant": variant, "point": point,
                            "variable": target, "model": name,
                            "lead_hours": 24, "period": "2024-12 (test)",
                            "n_train": int(train.sum()),
                            "n_days": int(test.sum()),
                            "best_iteration": int(m.best_iteration)
                            if name.startswith("daily_mos") else "",
                            **metrics(p, truth)})
                print(f"{variant} {point} {model} done")

    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "outputs" / "daily_imd_scores.csv", index=False)
    lines = [
        "# Daily Tmax/Tmin MOS trained directly on IMD (Dec 2024 test)",
        "",
        "All 7 points, +24 h. Target = IMD gridded daily Tmax/Tmin",
        "(1-degree cell, Gate 0 fallback). Variants: 2024only",
        "(train Jan-Sep 2024) vs 2023plus (adds 2023; ECMWF has",
        "no 2023 Previous Runs data, so ECMWF stays 2024-only).",
        "MAE averaged over the 7 points:",
        "",
        "| variant | variable | model | mean MAE (°C) | points beating persistence |",
        "|---|---|---|---|---|",
    ]
    mos = out[out.model.str.startswith("daily_mos")]
    pers = out[out.model == "persistence"].drop_duplicates(
        ["variant", "point", "variable"]).set_index(
        ["variant", "point", "variable"])["mae"]
    for (variant, variable, model), grp in mos.groupby(
            ["variant", "variable", "model"]):
        beats = sum(1 for _, r in grp.iterrows()
                    if r.mae < pers.loc[(variant, r.point, variable)])
        lines.append(f"| {variant} | {variable} | {model} | "
                     f"{grp.mae.mean():.2f} | {beats}/7 |")
    for (variant, variable, model), grp in out[
            ~out.model.str.startswith("daily_mos")].groupby(
            ["variant", "variable", "model"]):
        lines.append(f"| {variant} | {variable} | {model} | "
                     f"{grp.mae.mean():.2f} | - |")
    lines += ["", "Per-point detail: `daily_imd_scores.csv`.",
              "Caveats: 31 December days only; IMD gridded is a",
              "1-degree cell average, not station readings.", ""]
    (ROOT / "outputs" / "daily_imd_scores.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[9:]))


if __name__ == "__main__":
    main()
