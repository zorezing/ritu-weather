"""Phase 1 LightGBM MOS trainer (CPU, minutes per job).

One job = one (point, target, lead, model). Features come from the
raw forecast at valid time + calendar + static point info + one
observation-derived feature: persistence = truth at
(valid_time - lead_hours), i.e. the latest observation available at
issue time. That is not leakage (it uses only the past; see
tests/test_no_leakage.py), but live operation needs a recent-
observations feed to supply it. Chronological split: train < Oct
2024, validate Oct-Nov 2024 (early stopping), test Dec 2024.

Regression targets are trained as RESIDUALS (truth - raw forecast)
and the prediction is raw + correction. This matters: ECMWF dewpoint
day1 is missing Jan-Feb 2024, so an absolute-value model never sees
deep-winter values in training and fails badly in December (verified
2026-11-30: MAE 4.18 vs raw 1.06). The correction is near-stationary
across seasons, so residual MOS transfers.

Truth is ERA5 (Open-Meteo Archive) for now -- INTERIM only, per
docs/PLAN_v2.md Gate 0. Swap in IMD/CPCB truth when available; the
feature/split code does not change.

Precipitation is trained as a classifier (P(rain > 0.5 mm/h)) and
scored with Brier; other targets are regressors scored with MAE.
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

FORECAST_VARS = ["temperature_2m", "dew_point_2m", "relative_humidity_2m",
                 "precipitation", "wind_speed_10m", "wind_direction_10m"]
TRAIN_END = "2024-10-01"
VAL_END = "2024-12-01"


def build_frame(point: dict, target: str, lead_hours: int, model: str) -> pd.DataFrame:
    day = 1 if lead_hours == 24 else 2
    prev = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"previous_runs_{point['name']}.csv.gz", parse_dates=["time"])
    arch = pd.read_csv(ROOT / "data" / "openmeteo" /
                       f"archive_{point['name']}.csv.gz", parse_dates=["time"])
    df = prev.merge(arch, on="time", suffixes=("", "_truth")).sort_values("time")

    feats = {}
    for var in FORECAST_VARS:
        feats[f"fcst_{var}"] = df[f"{var}_previous_day{day}_{model}"]
    hour, doy = df["time"].dt.hour, df["time"].dt.dayofyear
    feats["hour_sin"], feats["hour_cos"] = np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24)
    feats["doy_sin"], feats["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    feats["lat"], feats["lon"] = point["lat"], point["lon"]
    feats["lead_hours"] = lead_hours
    # Persistence: observed value at issue time (valid_time - lead).
    # df is hourly with no gaps (8,784 rows for 2024), so a row shift
    # of lead_hours is a time shift of lead_hours. Past-only -> no
    # leakage. Added 2026-11-30: persistence beats raw models on IMD
    # daily Tmax/Tmin, so the corrector should see it.
    feats["persistence"] = df[target].shift(lead_hours)
    out = pd.DataFrame(feats)
    out["time"] = df["time"]
    out["truth"] = df[target]
    out["raw"] = df[f"{target}_previous_day{day}_{model}"]
    return out.dropna().reset_index(drop=True)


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
    p = job.params
    df = build_frame(points[p["point"]], p["target"], p["lead_hours"], p["model"])

    is_rain = p["target"] == "precipitation"
    # Residual MOS: learn the correction to the raw forecast, not the
    # absolute value (see module docstring).
    y = (df["truth"] > 0.5).astype(int) if is_rain else (df["truth"] - df["raw"])
    X = df.drop(columns=["time", "truth", "raw"])
    train = df["time"] < train_end
    val = (df["time"] >= train_end) & (df["time"] < val_end)
    test = df["time"] >= VAL_END

    params = dict(objective="binary" if is_rain else "regression",
                  learning_rate=cfg["learning_rate"], num_leaves=cfg["num_leaves"],
                  feature_fraction=0.9, bagging_fraction=0.9, bagging_freq=1,
                  verbose=-1, seed=42)
    dtrain = lgb.Dataset(X[train], y[train])
    dval = lgb.Dataset(X[val], y[val], reference=dtrain)

    def log_round(env) -> None:
        if env.iteration % 50 == 0:
            registry.append_metric(job.job_id, {
                "round": env.iteration,
                "val": float(env.evaluation_result_list[0][2]),
            })
            registry.heartbeat(worker, {
                "job_id": job.job_id, "phase": "training",
                "progress": min(1.0, env.iteration / cfg["n_estimators"]),
                "detail": f"round {env.iteration}",
            })

    model = lgb.train(params, dtrain, num_boost_round=cfg["n_estimators"],
                      valid_sets=[dval],
                      callbacks=[lgb.early_stopping(cfg["early_stopping"], verbose=False),
                                 log_round])
    pred = model.predict(X[test], num_iteration=model.best_iteration)
    truth_test = df.loc[test, "truth"].to_numpy()
    if not is_rain:
        pred = df.loc[test, "raw"].to_numpy() + pred  # raw + correction
    if is_rain:
        brier = float(np.mean((pred - (truth_test > 0.5)) ** 2))
        raw_prob = (df.loc[test, "raw"].to_numpy() > 0.5).astype(float)
        summary = {"brier": brier,
                   "brier_raw": float(np.mean((raw_prob - (truth_test > 0.5)) ** 2))}
    else:
        summary = _metrics(pred, truth_test)
        summary.update({f"{k}_raw": v for k, v in
                        _metrics(df.loc[test, "raw"].to_numpy(), truth_test).items()})
    summary.update({"best_iteration": int(model.best_iteration),
                    "n_train": int(train.sum()), "n_test": int(test.sum()),
                    "truth": "ERA5-interim",
                    "split": f"train<{train_end}, val<{val_end}, test>=Dec 2024"})

    MODELS_DIR.mkdir(exist_ok=True)
    model.save_model(str(MODELS_DIR / f"{job.job_id}.txt"))
    registry.append_metric(job.job_id, {"final": True, **summary})
    return summary


if __name__ == "__main__":  # manual single-job run for debugging
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--point", default="delhi_safdarjung")
    ap.add_argument("--target", default="temperature_2m")
    ap.add_argument("--lead", type=int, default=24)
    ap.add_argument("--model", default="ecmwf_ifs025")
    ap.add_argument("--shared-dir", default="runs")
    args = ap.parse_args()
    job = Job(job_id=f"mos-{args.point}-{args.target}-{args.lead}h-{args.model}",
              kind="mos", params={"point": args.point, "target": args.target,
                                  "lead_hours": args.lead, "model": args.model})
    print(json.dumps(train_job(job, Registry(args.shared_dir), "manual"), indent=2))
