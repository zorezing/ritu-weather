"""Export committed model outputs into web/data/forecast.json for the static demo site.

Reads ONLY generated outputs + config (AGENTS.md: the app side never re-runs or
recomputes the model):
    outputs/daily_aqi_predictions_dec2024.csv   per-day forecast / actual / persistence
    outputs/daily_aqi_alerts_dec2024.csv        alert days (forecast AQI > 300)
    outputs/daily_aqi_scores.csv                scorecard
    configs/delhi_ncr.yaml                      point labels

Alert probabilities are deliberately dropped (not shown on the site).
Regenerate after any re-run of src/train_daily_aqi.py:
    python web/scripts/export_data.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "data" / "forecast.json"

# CPCB CAAQMS station used as truth for each point (see DATA_SOURCES.md).
STATIONS = {
    "delhi_safdarjung": "IMD Lodhi Road, Delhi - IITM (site_109)",
    "delhi_palam": "IGI Airport (T3), Delhi - IITM (site_106)",
    "gurugram": "Vikas Sadan, Gurugram - HSPCB (site_146)",
    "noida": "Sector-116, Noida - UPPCB (site_5122)",
    "ghaziabad": "Sanjay Nagar, Ghaziabad - UPPCB (site_5081)",
    "faridabad": "New Industrial Town, Faridabad - HSPCB (site_5340)",
    "greater_noida": "Knowledge Park-III, Greater Noida - UPPCB (site_1541)",
}


def num(v):
    return None if pd.isna(v) else int(round(float(v)))


def main() -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "delhi_ncr.yaml").read_text(encoding="utf-8"))
    preds = pd.read_csv(ROOT / "outputs" / "daily_aqi_predictions_dec2024.csv")
    alerts = pd.read_csv(ROOT / "outputs" / "daily_aqi_alerts_dec2024.csv")
    scores = pd.read_csv(ROOT / "outputs" / "daily_aqi_scores.csv")

    truths = set(preds["truth"]) | set(scores["truth"])
    if truths != {"CPCB-measured"}:
        raise SystemExit(f"Refusing to export: truth is not CPCB-measured everywhere ({truths}).")

    points = [{"id": p["name"], "label": p["label"], "station": STATIONS.get(p["name"], "")}
              for p in cfg["points"]]

    days = {}
    for r in preds.itertuples(index=False):
        days.setdefault(r.date, {})[r.point] = {
            "forecast_aqi": num(r.forecast_aqi), "forecast_category": r.forecast_category,
            "actual_aqi": num(r.actual_aqi), "actual_category": r.actual_category,
            "persistence_aqi": num(r.persistence_aqi),
            "persistence_category": r.persistence_category,
        }

    alert_list = [{"date": r.date, "point": r.point, "forecast_aqi": num(r.forecast_aqi),
                   "category": r.category} for r in alerts.itertuples(index=False)]

    scorecard = [{
        "point": r.point, "mae_model": round(float(r.mae_model), 1),
        "mae_persistence": round(float(r.mae_persistence), 1),
        "cat_acc_model": round(float(r.aqi_cat_accuracy), 3),
        "cat_acc_persistence": round(float(r.aqi_cat_accuracy_persistence), 3),
        "alert_tp": int(r.alert_tp), "alert_fp": int(r.alert_fp), "alert_fn": int(r.alert_fn),
        "n_days": int(r.n_test_days)} for r in scores.itertuples(index=False)]

    data = {
        "title": "Next-day air quality, Delhi NCR - December 2024 replay",
        "truth": "CPCB measured, Dec 2024",
        "units": "CPCB AQI from 24-h mean PM2.5 (PM2.5 sub-index only)",
        "date_min": "2024-12-02", "date_max": "2024-12-31", "date_default": "2024-12-16",
        "alert_threshold": 300,
        "points": points, "days": days, "alerts": alert_list, "scorecard": scorecard,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"wrote {OUT} ({len(days)} days, {len(preds)} point-days, {len(alert_list)} alerts)")


if __name__ == "__main__":
    main()
