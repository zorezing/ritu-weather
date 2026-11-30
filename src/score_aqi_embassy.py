"""Next-day AQI scoring against US Embassy measured PM2.5.

Why: CPCB 2024 hourly data is unavailable (CPCB site 404s;
OpenAQ's CPCB sensors have a Oct 2022 - Feb 2025 gap —
verified by the local agent 2026-12-01). The US Embassy
monitor in New Delhi (via OpenAQ) DOES have 2024 measured
PM2.5, ~6 km from Safdarjung. This script scores the daily
AQI forecaster against that measured truth for Safdarjung
only, labelled honestly as US-Embassy-measured — NOT CPCB.
The CPCB auto-switch in train_daily_aqi.py is untouched.

Input (local agent delivers, has the OpenAQ key):
    data/embassy/us_embassy_newdelhi_2024.csv
    columns: time,pm2_5  (hourly, IST)

Usage:  python src/score_aqi_embassy.py
Outputs: outputs/daily_aqi_embassy_scores.{csv,md}
         outputs/daily_aqi_embassy_alerts_dec2024.csv
         outputs/presentation/07_aqi_embassy_chart.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.train_daily_aqi import pm25_to_aqi  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
POINT = "delhi_safdarjung"
EMBASSY_CSV = ROOT / "data" / "embassy" / "us_embassy_newdelhi_2024.csv"
TRAIN_END, VAL_END = "2024-10-01", "2024-12-01"
TRUTH_LABEL = "US-Embassy-measured (OpenAQ, ~6 km from Safdarjung)"


def daily_frame() -> pd.DataFrame:
    if not EMBASSY_CSV.exists():
        raise SystemExit(
            f"Missing {EMBASSY_CSV}\n"
            "Local agent: fetch US Embassy New Delhi PM2.5 hourly "
            "2024 from OpenAQ, save as time,pm2_5 (IST), commit "
            "the CSV to the repo (git add -f).")
    pm = pd.read_csv(EMBASSY_CSV, parse_dates=["time"])
    pm["date"] = pm["time"].dt.normalize()
    daily_pm = pm.groupby("date")["pm2_5"].agg(
        pm25_mean="mean", pm25_max="max", pm25_hours="count").reset_index()
    short = daily_pm["pm25_hours"] < 18
    daily_pm.loc[short, ["pm25_mean", "pm25_max"]] = np.nan
    daily_pm = daily_pm.drop(columns=["pm25_hours"])

    prev = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"previous_runs_{POINT}.csv.gz", parse_dates=["time"])
    prev["date"] = prev["time"].dt.normalize()
    g = prev.groupby("date")
    wx = pd.DataFrame({
        "fcst_tmean": g["temperature_2m_previous_day1_ecmwf_ifs025"].mean(),
        "fcst_tmin": g["temperature_2m_previous_day1_ecmwf_ifs025"].min(),
        "fcst_dew": g["dew_point_2m_previous_day1_ecmwf_ifs025"].mean(),
        "fcst_wind": g["wind_speed_10m_previous_day1_ecmwf_ifs025"].mean(),
        "fcst_precip": g["precipitation_previous_day1_ecmwf_ifs025"].sum(),
    }).reset_index()

    blh = pd.read_csv(ROOT / "data" / "openmeteo" /
                      f"blh_{POINT}.csv.gz", parse_dates=["time"])
    blh["date"] = blh["time"].dt.normalize()
    arch = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"archive_{POINT}.csv.gz", parse_dates=["time"])
    arch["date"] = arch["time"].dt.normalize()
    blh_daily = blh.groupby("date")["boundary_layer_height"].agg(
        blh_mean="mean", blh_min="min").reset_index()
    wind_daily = arch.groupby("date")["wind_speed_10m"].mean().rename(
        "wind_today").reset_index()

    df = daily_pm.merge(wx, on="date").merge(blh_daily, on="date").merge(
        wind_daily, on="date").sort_values("date").reset_index(drop=True)
    full = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    df = df.set_index("date").reindex(full).rename_axis("date").reset_index()
    firms_path = ROOT / "data" / "firms" / "fires_daily.csv"
    if firms_path.exists():
        fires = pd.read_csv(firms_path, parse_dates=["date"])
        fires["fires_total"] = (fires["fire_count_punjab"] +
                                fires["fire_count_haryana"])
        df = df.merge(fires[["date", "fires_total"]], on="date", how="left")
        df["fires_lag1"] = df["fires_total"].shift(1)
        df = df.drop(columns=["fires_total"])
    # Lag observed BLH/wind one day (past-only at issue time).
    df["blh_mean"] = df["blh_mean"].shift(1)
    df["blh_min"] = df["blh_min"].shift(1)
    df["wind_today"] = df["wind_today"].shift(1)
    df["ventilation"] = df["wind_today"] * df["blh_mean"]
    df["pm25_lag2"] = df["pm25_mean"].shift(1)
    df["pm25_7d"] = df["pm25_mean"].rolling(7).mean()
    doy = df["date"].dt.dayofyear
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    df["target"] = df["pm25_mean"].shift(-1)
    df["target_date"] = df["date"].shift(-1)
    # Keep feature NaNs (LightGBM handles them; ERA5 BLH is
    # null Jan-Jun 2024).
    return df.dropna(subset=["target", "pm25_mean"]).reset_index(drop=True)


def main() -> None:
    import lightgbm as lgb

    cfg = yaml.safe_load((ROOT / "configs" / "train_low_vram.yaml").read_text())["mos"]
    df = daily_frame()
    y = df["target"] - df["pm25_mean"]
    X = df.drop(columns=["date", "target", "target_date"])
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
    pred = np.clip(df.loc[test, "pm25_mean"].to_numpy() +
                   m.predict(X[test], num_iteration=m.best_iteration), 0, None)
    quantiles = {}
    for alpha in (0.1, 0.5, 0.9):
        qp = dict(params, objective="quantile", alpha=alpha)
        qm = lgb.train(qp, lgb.Dataset(X[train], y[train]),
                       num_boost_round=cfg["n_estimators"],
                       valid_sets=[lgb.Dataset(X[val], y[val])],
                       callbacks=[lgb.early_stopping(cfg["early_stopping"],
                                                     verbose=False)])
        quantiles[alpha] = np.clip(
            df.loc[test, "pm25_mean"].to_numpy() +
            qm.predict(X[test], num_iteration=qm.best_iteration), 0, None)
    q10, q50, q90 = quantiles[0.1], quantiles[0.5], quantiles[0.9]
    thr = 120.0
    prob_vp = np.clip(np.where(
        thr <= q10, 0.95,
        np.where(thr <= q50, 0.9 - 0.4 * (thr - q10) / np.maximum(q50 - q10, 1e-6),
                 np.where(thr <= q90, 0.5 - 0.4 * (thr - q50) / np.maximum(q90 - q50, 1e-6),
                          0.05))), 0.01, 0.99)

    truth = df.loc[test, "target"].to_numpy()
    persist = df.loc[test, "pm25_mean"].to_numpy()
    pred_aqi = [pm25_to_aqi(v) for v in pred]
    true_aqi = [pm25_to_aqi(v) for v in truth]
    pers_aqi = [pm25_to_aqi(v) for v in persist]
    mae = float(np.abs(pred - truth).mean())
    mae_p = float(np.abs(persist - truth).mean())
    cat_acc = float(np.mean([a[1] == b[1] for a, b in zip(pred_aqi, true_aqi)]))
    cat_acc_p = float(np.mean([a[1] == b[1] for a, b in zip(pers_aqi, true_aqi)]))
    alert_pred = np.array([a[0] > 300 for a in pred_aqi])
    alert_true = np.array([a[0] > 300 for a in true_aqi])
    tp = int((alert_pred & alert_true).sum())
    fp = int((alert_pred & ~alert_true).sum())
    fn = int((~alert_pred & alert_true).sum())

    row = {"point": POINT, "truth": TRUTH_LABEL,
           "mae_model": mae, "mae_persistence": mae_p,
           "aqi_cat_accuracy": cat_acc,
           "aqi_cat_accuracy_persistence": cat_acc_p,
           "alert_tp": tp, "alert_fp": fp, "alert_fn": fn,
           "n_test_days": int(test.sum()),
           "best_iteration": int(m.best_iteration)}
    pd.DataFrame([row]).to_csv(
        ROOT / "outputs" / "daily_aqi_embassy_scores.csv", index=False)

    tf = df.loc[test, ["target_date"]].copy()
    tf["pred_aqi"] = [a[0] for a in pred_aqi]
    tf["true_aqi"] = [a[0] for a in true_aqi]
    tf["pred_category"] = [a[1] for a in pred_aqi]
    tf["prob_very_poor"] = prob_vp
    alerts = []
    for _, r in tf[tf.pred_aqi > 300].iterrows():
        alerts.append({
            "date": str(r.target_date.date()), "point": POINT,
            "forecast_aqi": round(r.pred_aqi), "category": r.pred_category,
            "prob_very_poor_pct": round(100 * r.prob_very_poor),
            "alert": f"AQI {r.pred_category} tomorrow at {POINT} "
                     f"(forecast AQI {round(r.pred_aqi)}, "
                     f"{round(100 * r.prob_very_poor)}% chance of "
                     f"Very Poor or worse) — limit outdoor exposure",
            "actual_aqi": round(r.true_aqi)})
    pd.DataFrame(alerts).to_csv(
        ROOT / "outputs" / "daily_aqi_embassy_alerts_dec2024.csv", index=False)

    lines = [
        "# Next-day AQI vs US Embassy measured PM2.5 — Dec 2024",
        "",
        f"Truth: **{TRUTH_LABEL}**. Safdarjung point only.",
        "Same model/split as `train_daily_aqi.py`.",
        "",
        f"- PM2.5 MAE: model **{mae:.1f}** vs persistence {mae_p:.1f} µg/m³",
        f"- AQI category accuracy: **{cat_acc:.0%}** vs persistence {cat_acc_p:.0%}",
        f"- Alerts (AQI>300): TP {tp} / FP {fp} / FN {fn} "
        f"over {int(test.sum())} test days",
        "",
        "Caveats: single site, ~6 km from the Safdarjung point;",
        "December only (31 days). Other 6 points still scored",
        "against CAMS interim until CPCB data lands.", ""]
    (ROOT / "outputs" / "daily_aqi_embassy_scores.md").write_text("\n".join(lines), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(tf.target_date, tf.true_aqi, label="Actual AQI (US Embassy measured)", lw=2)
    ax.plot(tf.target_date, tf.pred_aqi, label="Forecast AQI", lw=2)
    ax.axhline(300, color="red", ls="--", lw=1, label="Alert threshold (300)")
    ax.set_title("Next-day AQI forecast vs measured — Safdarjung, Dec 2024")
    ax.set_ylabel("AQI")
    ax.legend()
    ax.tick_params(axis="x", rotation=30)
    fig.tight_layout()
    chart = ROOT / "outputs" / "presentation" / "07_aqi_embassy_chart.png"
    chart.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(chart, dpi=150)
    print("\n".join(lines[4:9]))
    print("wrote", chart)


if __name__ == "__main__":
    main()
