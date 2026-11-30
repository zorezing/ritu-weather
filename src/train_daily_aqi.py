"""Next-day AQI forecaster (hackathon headline product).

Predicts tomorrow's 24h-mean PM2.5 per NCR point, converts to
CPCB AQI + category, and emits threshold alerts (Very Poor
>300, Severe >400). Residual LightGBM over persistence
(tomorrow = today), same chronological split as everything
else (train <2024-10-01, val Oct-Nov, test Dec 2024).

Truth: CPCB measured PM2.5 when data/cpcb/cpcb_<point>.csv
exists (columns: time, pm2_5 hourly); otherwise CAMS interim
(MODELLED, not measured — scores are pipeline proof only,
never quote as skill).

Features (past/issue-time only): today's PM2.5 mean/max,
2-day lag, 7-day mean; ECMWF +24h forecast aggregates for
tomorrow (temp, dewpoint, wind, precip); today's boundary
layer height (ERA5 archive) and ventilation index
(wind x BLH).

Usage:  python src/train_daily_aqi.py
Outputs: outputs/daily_aqi_scores.{csv,md}
         outputs/daily_aqi_alerts_dec2024.csv
         outputs/daily_aqi_predictions_dec2024.csv (per day, per point)
         outputs/presentation/06_aqi_error_chart.png
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
TRAIN_END, VAL_END = "2024-10-01", "2024-12-01"

# CPCB PM2.5 breakpoints: (conc_lo, conc_hi, aqi_lo, aqi_hi, category)
AQI_BANDS = [
    (0, 30, 0, 50, "Good"),
    (31, 60, 51, 100, "Satisfactory"),
    (61, 90, 101, 200, "Moderate"),
    (91, 120, 201, 300, "Poor"),
    (121, 250, 301, 400, "Very Poor"),
    (251, 500, 401, 500, "Severe"),
]


def pm25_to_aqi(pm: float) -> tuple[float, str]:
    if pd.isna(pm):
        return np.nan, ""
    for clo, chi, alo, ahi, cat in AQI_BANDS:
        if pm <= chi:
            aqi = alo + (ahi - alo) * (pm - clo) / (chi - clo)
            return float(aqi), cat
    return 500.0, "Severe"


def daily_frame(point: str) -> tuple[pd.DataFrame, str]:
    cpcb_path = ROOT / "data" / "cpcb" / f"cpcb_{point}.csv"
    if cpcb_path.exists():
        pm = pd.read_csv(cpcb_path, parse_dates=["time"])
        truth_src = "CPCB-measured"
    else:
        pm = pd.read_csv(ROOT / "data" / "airquality" /
                         f"cams_{point}.csv.gz", parse_dates=["time"])
        truth_src = "CAMS-interim (modelled, NOT measured)"
    pm["date"] = pm["time"].dt.normalize()
    daily_pm = pm.groupby("date")["pm2_5"].agg(
        pm25_mean="mean", pm25_max="max", pm25_hours="count").reset_index()
    # CPCB daily-mean rule: a day needs >= 18 valid hours,
    # else the daily mean is not reported.
    short = daily_pm["pm25_hours"] < 18
    daily_pm.loc[short, ["pm25_mean", "pm25_max"]] = np.nan
    daily_pm = daily_pm.drop(columns=["pm25_hours"])

    prev = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"previous_runs_{point}.csv.gz", parse_dates=["time"])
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
                      f"blh_{point}.csv.gz", parse_dates=["time"])
    blh["date"] = blh["time"].dt.normalize()
    arch = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"archive_{point}.csv.gz", parse_dates=["time"])
    arch["date"] = arch["time"].dt.normalize()
    blh_daily = blh.groupby("date")["boundary_layer_height"].agg(
        blh_mean="mean", blh_min="min").reset_index()
    wind_daily = arch.groupby("date")["wind_speed_10m"].mean().rename(
        "wind_today").reset_index()

    df = daily_pm.merge(wx, on="date").merge(blh_daily, on="date").merge(
        wind_daily, on="date").sort_values("date").reset_index(drop=True)
    # Reindex to a full calendar BEFORE any shift(): with
    # missing days, row shifts would silently use the wrong
    # day's values as "yesterday"/"tomorrow".
    full = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    df = df.set_index("date").reindex(full).rename_axis("date").reset_index()
    # Optional FIRMS stubble-fire counts (local agent delivers
    # data/firms/fires_daily.csv; absent -> feature skipped).
    firms_path = ROOT / "data" / "firms" / "fires_daily.csv"
    if firms_path.exists():
        fires = pd.read_csv(firms_path, parse_dates=["date"])
        fires["fires_total"] = (fires["fire_count_punjab"] +
                                fires["fire_count_haryana"])
        df = df.merge(fires[["date", "fires_total"]], on="date", how="left")
        df["fires_lag1"] = df["fires_total"].shift(1)
        df = df.drop(columns=["fires_total"])
    # BLH/wind are OBSERVED (ERA5 reanalysis), so use them
    # lagged one day: yesterday's values are fully known at
    # issue time; same-day aggregates would include hours
    # after issue (leakage). See AGENTS.md invariant 3.
    df["blh_mean"] = df["blh_mean"].shift(1)
    df["blh_min"] = df["blh_min"].shift(1)
    df["wind_today"] = df["wind_today"].shift(1)
    df["ventilation"] = df["wind_today"] * df["blh_mean"]
    df["pm25_lag2"] = df["pm25_mean"].shift(1)
    df["pm25_7d"] = df["pm25_mean"].rolling(7).mean()
    doy = df["date"].dt.dayofyear
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    # Target: TOMORROW's mean PM2.5. Features dated today;
    # wx columns are the +24h forecast valid tomorrow.
    df["target"] = df["pm25_mean"].shift(-1)
    df["target_date"] = df["date"].shift(-1)
    # Drop only rows without a target/persistence value.
    # Feature NaNs are kept: LightGBM handles them natively,
    # and ERA5 archive BLH is null Jan-Jun 2024 (dropping
    # those rows would halve the training set).
    return df.dropna(subset=["target", "pm25_mean"]).reset_index(drop=True), truth_src


CV_FOLDS = [("2024-05-01", "2024-07-01"),
            ("2024-07-01", "2024-09-01"),
            ("2024-09-01", "2024-11-01"),
            ("2024-10-01", "2024-12-01")]


def fit_model(lgb, params, X, y, dates, cfg, use_cv: bool):
    """Train one LightGBM model. Default: single Oct-Nov val
    early stopping. With use_cv: expanding-window CV inside
    <2024-12-01 picks the iteration count (median), then
    retrain on all pre-December data. December is never used
    for selection either way."""
    train = dates < TRAIN_END
    val = (dates >= TRAIN_END) & (dates < VAL_END)
    if not use_cv:
        m = lgb.train(params, lgb.Dataset(X[train], y[train]),
                      num_boost_round=cfg["n_estimators"],
                      valid_sets=[lgb.Dataset(X[val], y[val])],
                      callbacks=[lgb.early_stopping(cfg["early_stopping"],
                                                    verbose=False)])
        return m, int(m.best_iteration), "early_stopping"
    best_iters = []
    for f_train_end, f_val_end in CV_FOLDS:
        f_train = dates < f_train_end
        f_val = (dates >= f_train_end) & (dates < f_val_end)
        fm = lgb.train(params, lgb.Dataset(X[f_train], y[f_train]),
                       num_boost_round=cfg["n_estimators"],
                       valid_sets=[lgb.Dataset(X[f_val], y[f_val])],
                       callbacks=[lgb.early_stopping(cfg["early_stopping"],
                                                     verbose=False)])
        best_iters.append(int(fm.best_iteration))
    n_rounds = max(10, int(np.median(best_iters)))
    pre_dec = dates < VAL_END
    m = lgb.train(params, lgb.Dataset(X[pre_dec], y[pre_dec]),
                  num_boost_round=n_rounds)
    return m, n_rounds, f"cv(median of {best_iters})"


def main() -> None:
    import argparse

    import lightgbm as lgb

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cv", action="store_true",
                    help="expanding-window CV iteration selection "
                         "(default: single Oct-Nov early stopping)")
    args = ap.parse_args()

    cfg = yaml.safe_load((ROOT / "configs" / "train_low_vram.yaml").read_text())["mos"]
    points = [p["name"] for p in
              yaml.safe_load((ROOT / "configs" / "delhi_ncr.yaml").read_text())["points"]]
    rows, alert_rows, test_frames = [], [], {}
    pred_frames = []
    for point in points:
        df, truth_src = daily_frame(point)
        y = df["target"] - df["pm25_mean"]  # residual over persistence
        X = df.drop(columns=["date", "target", "target_date"])
        train = df["date"] < TRAIN_END
        val = (df["date"] >= TRAIN_END) & (df["date"] < VAL_END)
        test = df["date"] >= VAL_END
        params = dict(objective="regression",
                      learning_rate=cfg["learning_rate"],
                      num_leaves=cfg["num_leaves"],
                      feature_fraction=0.9, bagging_fraction=0.9,
                      bagging_freq=1, verbose=-1, seed=42)
        m, n_iter, fit_mode = fit_model(lgb, params, X, y, df["date"],
                                        cfg, args.cv)
        pred = df.loc[test, "pm25_mean"].to_numpy() + m.predict(
            X[test], num_iteration=n_iter)
        pred = np.clip(pred, 0, None)
        # Quantile models -> P(tomorrow AQI > 300), i.e.
        # P(PM2.5 > 120). CDF interpolated from q10/q50/q90.
        quantiles = {}
        for alpha in (0.1, 0.5, 0.9):
            qp = dict(params, objective="quantile", alpha=alpha)
            qm, q_iter, _ = fit_model(lgb, qp, X, y, df["date"],
                                      cfg, args.cv)
            quantiles[alpha] = np.clip(
                df.loc[test, "pm25_mean"].to_numpy() +
                qm.predict(X[test], num_iteration=q_iter), 0, None)
        q10, q50, q90 = quantiles[0.1], quantiles[0.5], quantiles[0.9]
        thr = 120.0
        prob_vp = np.where(
            thr <= q10, 0.95,
            np.where(thr <= q50, 0.9 - 0.4 * (thr - q10) / np.maximum(q50 - q10, 1e-6),
                     np.where(thr <= q90, 0.5 - 0.4 * (thr - q50) / np.maximum(q90 - q50, 1e-6),
                              0.05)))
        prob_vp = np.clip(prob_vp, 0.01, 0.99)
        truth = df.loc[test, "target"].to_numpy()
        persist = df.loc[test, "pm25_mean"].to_numpy()

        def mae(p): return float(np.abs(p - truth).mean())
        pred_aqi = [pm25_to_aqi(v) for v in pred]
        true_aqi = [pm25_to_aqi(v) for v in truth]
        pers_aqi = [pm25_to_aqi(v) for v in persist]
        cat_acc = float(np.mean([a[1] == b[1]
                                 for a, b in zip(pred_aqi, true_aqi)]))
        cat_acc_p = float(np.mean([a[1] == b[1]
                                   for a, b in zip(pers_aqi, true_aqi)]))
        # Alert eval: predicted AQI > 300 (Very Poor+)
        alert_pred = np.array([a[0] > 300 for a in pred_aqi])
        alert_true = np.array([a[0] > 300 for a in true_aqi])
        tp = int((alert_pred & alert_true).sum())
        fp = int((alert_pred & ~alert_true).sum())
        fn = int((~alert_pred & alert_true).sum())
        rows.append({
            "point": point, "truth": truth_src,
            "mae_model": mae(pred), "mae_persistence": mae(persist),
            "aqi_cat_accuracy": cat_acc, "aqi_cat_accuracy_persistence": cat_acc_p,
            "alert_tp": tp, "alert_fp": fp, "alert_fn": fn,
            "n_test_days": int(test.sum()),
            "best_iteration": n_iter, "fit_mode": fit_mode})
        tf = df.loc[test, ["target_date"]].copy()
        tf["pred_pm25"] = pred
        tf["true_pm25"] = truth
        tf["pred_aqi"] = [a[0] for a in pred_aqi]
        tf["true_aqi"] = [a[0] for a in true_aqi]
        tf["pred_category"] = [a[1] for a in pred_aqi]
        tf["prob_very_poor"] = prob_vp
        test_frames[point] = tf
        # Per-day test predictions for the app/demo site (read-only
        # consumers must not re-run the model; AGENTS.md).
        pred_frames.append(pd.DataFrame({
            "date": tf["target_date"].dt.strftime("%Y-%m-%d").to_numpy(),
            "point": point, "truth": truth_src,
            "forecast_pm25": np.round(pred, 1),
            "forecast_aqi": np.round([a[0] for a in pred_aqi]),
            "forecast_category": [a[1] for a in pred_aqi],
            "actual_pm25": np.round(truth, 1),
            "actual_aqi": np.round([a[0] for a in true_aqi]),
            "actual_category": [a[1] for a in true_aqi],
            "persistence_pm25": np.round(persist, 1),
            "persistence_aqi": np.round([a[0] for a in pers_aqi]),
            "persistence_category": [a[1] for a in pers_aqi]}))
        for _, r in tf[tf.pred_aqi > 300].iterrows():
            alert_rows.append({
                "date": str(r.target_date.date()), "point": point,
                "forecast_aqi": round(r.pred_aqi),
                "category": r.pred_category,
                "prob_very_poor_pct": round(100 * r.prob_very_poor),
                "alert": f"AQI {r.pred_category} tomorrow at {point} "
                         f"(forecast AQI {round(r.pred_aqi)}, "
                         f"{round(100 * r.prob_very_poor)}% chance of "
                         f"Very Poor or worse) — limit outdoor exposure",
                "actual_aqi": round(r.true_aqi)})
        print(f"{point}: MAE {mae(pred):.1f} vs persist {mae(persist):.1f}, "
              f"cat acc {cat_acc:.0%} vs {cat_acc_p:.0%}, alerts tp{tp}/fp{fp}/fn{fn}")

    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "outputs" / "daily_aqi_scores.csv", index=False)
    pd.DataFrame(alert_rows).to_csv(
        ROOT / "outputs" / "daily_aqi_alerts_dec2024.csv", index=False)
    pd.concat(pred_frames, ignore_index=True).to_csv(
        ROOT / "outputs" / "daily_aqi_predictions_dec2024.csv", index=False)

    # Truth is PER POINT (CPCB where measured data exists,
    # CAMS interim elsewhere) — never label the whole table
    # with one point's truth, and never average across truth
    # sources.
    truth_by_point = dict(zip(out.point, out.truth))
    saf_truth = truth_by_point.get("delhi_safdarjung", "")
    lines = [
        "# Next-day AQI forecaster — December 2024 test",
        "",
        "Target: tomorrow's 24h-mean PM2.5 → CPCB AQI/category.",
        "Residual LightGBM over persistence; ECMWF weather +",
        "boundary layer height + ventilation features.",
        "Truth differs by point — see the truth column.",
        "",
        "| point | truth | MAE model | MAE persistence | AQI category acc. | (persistence) | alerts TP/FP/FN |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, r in out.iterrows():
        lines.append(
            f"| {r.point} | {r.truth} | {r.mae_model:.1f} | "
            f"{r.mae_persistence:.1f} | {r.aqi_cat_accuracy:.0%} | "
            f"{r.aqi_cat_accuracy_persistence:.0%} | "
            f"{r.alert_tp}/{r.alert_fp}/{r.alert_fn} |")
    lines.append("")
    for truth_src, grp in out.groupby("truth"):
        lines.append(
            f"Mean over {len(grp)} point(s) with truth "
            f"**{truth_src}**: MAE model {grp.mae_model.mean():.1f} vs "
            f"persistence {grp.mae_persistence.mean():.1f} µg/m³; "
            f"category accuracy {grp.aqi_cat_accuracy.mean():.0%} vs "
            f"{grp.aqi_cat_accuracy_persistence.mean():.0%}.")
    lines += ["", "Alerts (AQI>300) for Dec 2024: "
              "`daily_aqi_alerts_dec2024.csv`.", ""]
    (ROOT / "outputs" / "daily_aqi_scores.md").write_text(
        "\n".join(lines), encoding="utf-8")

    # Error chart: Safdarjung predicted vs actual AQI + per-point MAE
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(10, 7))
    tf = test_frames["delhi_safdarjung"]
    axes[0].plot(tf.target_date, tf.true_aqi, label="Actual AQI", lw=2)
    axes[0].plot(tf.target_date, tf.pred_aqi, label="Forecast AQI", lw=2)
    axes[0].axhline(300, color="red", ls="--", lw=1, label="Alert threshold (300)")
    axes[0].set_title(f"Next-day AQI forecast vs actual — Safdarjung, Dec 2024\n"
                      f"truth: {saf_truth}")
    axes[0].set_ylabel("AQI")
    axes[0].legend()
    axes[0].tick_params(axis="x", rotation=30)
    x = np.arange(len(out))
    axes[1].bar(x - 0.2, out.mae_model, 0.4, label="Model")
    axes[1].bar(x + 0.2, out.mae_persistence, 0.4, label="Persistence")
    axes[1].set_xticks(x, out.point, rotation=20, ha="right")
    axes[1].set_ylabel("PM2.5 MAE (µg/m³)")
    axes[1].set_title("Next-day PM2.5 error by point (lower is better)")
    axes[1].legend()
    fig.tight_layout()
    chart = ROOT / "outputs" / "presentation" / "06_aqi_error_chart.png"
    chart.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(chart, dpi=150)
    print("wrote", chart)
    print("\n".join(lines[7:]))


if __name__ == "__main__":
    main()
