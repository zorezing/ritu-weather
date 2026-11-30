"""Bare-minimum PM2.5 pollution forecaster (LightGBM, CPU).

One job = one point, +24 h. Predicts PM2.5 at valid time t from:
- ECMWF weather forecast for t issued 24 h earlier (Previous Runs
  day1: temperature, dewpoint, RH, wind, precipitation) -- wind and
  humidity drive dispersion, the main day-to-day PM2.5 signal;
- PM2.5 observed 24 h earlier (persistence predictor) and its
  trailing 24 h mean;
- calendar features.
Trained as a RESIDUAL over persistence: target = PM2.5(t) - PM2.5(t-24h),
prediction = PM2.5(t-24h) + correction. Baseline scored alongside:
persistence itself.

TRUTH STATUS (read before quoting numbers): measured CPCB PM2.5 is
the headline truth (docs/PLAN_v2.md Gate 0) but CPCB endpoints were
unreachable from the dev VM on 2026-11-30, so this trainer currently
falls back to CAMS modelled PM2.5 (data/airquality/) as INTERIM
target -- plumbing proof only, exactly like ERA5 in Phase 0. When
`src/fetch_cpcb.py` succeeds (try from an India network), save
`data/cpcb/cpcb_<point>.csv` with columns time,pm2_5 and this
trainer picks it up automatically; only then are scores quotable.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from training.jobs import Job, Registry

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"
TRAIN_CFG_PATH = ROOT / "configs" / "train_low_vram.yaml"
MODELS_DIR = ROOT / "models"
TRAIN_END = "2024-10-01"
VAL_END = "2024-12-01"
WEATHER_VARS = ["temperature_2m", "dew_point_2m", "relative_humidity_2m",
                "wind_speed_10m", "wind_direction_10m", "precipitation"]


def load_pm25(point_name: str) -> tuple[pd.DataFrame, str]:
    cpcb_path = ROOT / "data" / "cpcb" / f"cpcb_{point_name}.csv"
    if cpcb_path.exists():
        df = pd.read_csv(cpcb_path, parse_dates=["time"])
        return df[["time", "pm2_5"]], "CPCB-measured"
    df = pd.read_csv(ROOT / "data" / "airquality" / f"cams_{point_name}.csv.gz",
                     parse_dates=["time"])
    return df[["time", "pm2_5"]], "CAMS-interim (modelled, NOT measured)"


def build_frame(point: dict) -> tuple[pd.DataFrame, str]:
    pm, truth_source = load_pm25(point["name"])
    prev = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"previous_runs_{point['name']}.csv.gz", parse_dates=["time"])
    df = pm.merge(prev, on="time", how="inner").sort_values("time").reset_index(drop=True)

    feats = {}
    for var in WEATHER_VARS:
        feats[f"fcst_{var}"] = df[f"{var}_previous_day1_ecmwf_ifs025"]
    wd = np.deg2rad(df["wind_direction_10m_previous_day1_ecmwf_ifs025"])
    feats["wind_sin"], feats["wind_cos"] = np.sin(wd), np.cos(wd)
    feats["pm25_lag24"] = df["pm2_5"].shift(24)
    feats["pm25_mean24_lag"] = df["pm2_5"].shift(24).rolling(24).mean()
    hour, doy = df["time"].dt.hour, df["time"].dt.dayofyear
    feats["hour_sin"], feats["hour_cos"] = np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24)
    feats["doy_sin"], feats["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    out = pd.DataFrame(feats)
    out["time"] = df["time"]
    out["truth"] = df["pm2_5"]
    out["persistence"] = feats["pm25_lag24"]
    return out.dropna().reset_index(drop=True), truth_source


def _metrics(pred: np.ndarray, truth: np.ndarray) -> dict:
    err = pred - truth
    return {"mae": float(np.abs(err).mean()),
            "rmse": float(np.sqrt((err ** 2).mean())),
            "bias": float(err.mean())}


def train_job(job: Job, registry: Registry, worker: str,
              train_end: str = TRAIN_END, val_end: str = VAL_END) -> dict:
    import lightgbm as lgb

    cfg = yaml.safe_load(TRAIN_CFG_PATH.read_text())["mos"]
    points = {p["name"]: p for p in yaml.safe_load(CONFIG_PATH.read_text())["points"]}
    df, truth_source = build_frame(points[job.params["point"]])

    y = df["truth"] - df["persistence"]  # residual over persistence
    X = df.drop(columns=["time", "truth", "persistence"])
    train = df["time"] < train_end
    val = (df["time"] >= train_end) & (df["time"] < val_end)
    test = df["time"] >= VAL_END

    dtrain = lgb.Dataset(X[train], y[train])
    dval = lgb.Dataset(X[val], y[val], reference=dtrain)

    def log_round(env) -> None:
        if env.iteration % 50 == 0:
            registry.append_metric(job.job_id, {
                "round": env.iteration,
                "val": float(env.evaluation_result_list[0][2])})
            registry.heartbeat(worker, {
                "job_id": job.job_id, "phase": "training",
                "progress": min(1.0, env.iteration / cfg["n_estimators"]),
                "detail": f"round {env.iteration}"})

    model = lgb.train(
        dict(objective="regression", learning_rate=cfg["learning_rate"],
             num_leaves=cfg["num_leaves"], feature_fraction=0.9,
             bagging_fraction=0.9, bagging_freq=1, verbose=-1, seed=42),
        dtrain, num_boost_round=cfg["n_estimators"], valid_sets=[dval],
        callbacks=[lgb.early_stopping(cfg["early_stopping"], verbose=False),
                   log_round])

    pred = df.loc[test, "persistence"].to_numpy() + model.predict(
        X[test], num_iteration=model.best_iteration)
    truth_test = df.loc[test, "truth"].to_numpy()
    summary = _metrics(pred, truth_test)
    summary.update({f"{k}_persistence": v for k, v in
                    _metrics(df.loc[test, "persistence"].to_numpy(), truth_test).items()})
    summary.update({"best_iteration": int(model.best_iteration),
                    "n_train": int(train.sum()), "n_test": int(test.sum()),
                    "truth": truth_source,
                    "baseline": "persistence (PM2.5 24h ago)",
                    "split": f"train<{train_end}, val<{val_end}, test>=Dec 2024"})

    MODELS_DIR.mkdir(exist_ok=True)
    model.save_model(str(MODELS_DIR / f"{job.job_id}.txt"))
    registry.append_metric(job.job_id, {"final": True, **summary})
    return summary


if __name__ == "__main__":  # manual single-job run for debugging
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--point", default="delhi_safdarjung")
    ap.add_argument("--shared-dir", default="runs")
    args = ap.parse_args()
    job = Job(job_id=f"pollution-{args.point}-pm2_5-24h", kind="pollution",
              params={"point": args.point, "lead_hours": 24})
    print(json.dumps(train_job(job, Registry(args.shared_dir), "manual"), indent=2))
