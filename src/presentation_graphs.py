"""Presentation graphs for ritu-weather.

Builds clean, slide-ready charts from the project's real recorded
results (learning curve + Phase 0 scores). One chart (04) is a
projection and is labelled as an estimate on the chart itself.

Usage:  python src/presentation_graphs.py
Output: outputs/presentation/*.png
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "presentation"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 13, "axes.titlesize": 16, "axes.labelsize": 13,
    "xtick.labelsize": 11, "ytick.labelsize": 11, "legend.fontsize": 10,
    "figure.dpi": 150,
})
COLORS = {"gfs": "#d64541", "ecmwf": "#2471a3", "pm": "#7d3c98",
          "raw": "#aeb6bf", "mos": "#1e8449"}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / name)


# ---------- 01: learning curve (measured) ----------
def learning_curve():
    df = pd.read_csv(ROOT / "outputs" / "learning_curve.csv")
    df = df[df.status == "done"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    labels = {
        "mos-delhi_safdarjung-temperature_2m-24h-gfs_seamless": ("GFS temperature", COLORS["gfs"]),
        "mos-delhi_safdarjung-dew_point_2m-24h-gfs_seamless": ("GFS dewpoint", "#e67e22"),
        "mos-delhi_safdarjung-temperature_2m-24h-ecmwf_ifs025": ("ECMWF temperature", COLORS["ecmwf"]),
        "mos-delhi_safdarjung-dew_point_2m-24h-ecmwf_ifs025": ("ECMWF dewpoint", "#48c9b0"),
    }
    ax = axes[0]
    for job, (label, color) in labels.items():
        g = df[df.job_id == job].sort_values("n_train")
        ax.plot(g.n_train, g.mae, marker="o", lw=2.5, color=color, label=label)
        ax.axhline(g.mae_raw.iloc[0], ls="--", color=color, alpha=0.45)
    ax.set_title("Weather correction: error vs training data")
    ax.set_xlabel("Training rows (hourly examples)")
    ax.set_ylabel("Dec 2024 test error, MAE (°C)")
    ax.legend(title="dashed = raw model", loc="upper right")
    ax.grid(alpha=0.3)

    ax = axes[1]
    g = df[df.kind == "pollution"].sort_values("n_train")
    ax.plot(g.n_train, g.mae, marker="o", lw=2.5, color=COLORS["pm"], label="PM2.5 model")
    ax.axhline(g.mae_persistence.iloc[0], ls="--", color=COLORS["pm"], alpha=0.45,
               label="persistence (tomorrow = today)")
    ax.set_title("PM2.5 forecast: error vs training data")
    ax.set_xlabel("Training rows (hourly examples)")
    ax.set_ylabel("Dec 2024 test error, MAE (µg/m³)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.suptitle("More training data → lower error (measured, fixed Dec 2024 test)",
                 fontsize=17, fontweight="bold")
    save(fig, "01_learning_curve.png")


# ---------- 02: raw vs corrected (measured) ----------
def raw_vs_corrected():
    jobs = ["GFS\ntemperature", "GFS\ndewpoint", "ECMWF\ntemperature", "ECMWF\ndewpoint"]
    raw = [3.77, 9.53, 0.67, 0.79]
    mos = [2.10, 2.12, 0.63, 0.84]
    x = np.arange(len(jobs))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(x - 0.2, raw, 0.4, color=COLORS["raw"], label="Raw global model")
    ax.bar(x + 0.2, mos, 0.4, color=COLORS["mos"], label="After ritu-weather correction")
    for i, (r, m) in enumerate(zip(raw, mos)):
        ax.text(i - 0.2, r + 0.15, f"{r:.2f}", ha="center", fontsize=11)
        ax.text(i + 0.2, m + 0.15, f"{m:.2f}", ha="center", fontsize=11, fontweight="bold")
    ax.set_xticks(x, jobs)
    ax.set_ylabel("Dec 2024 test error, MAE (°C)")
    ax.set_title("Raw model vs corrected — Safdarjung, +24 h (measured)",
                 fontweight="bold")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.text(0.01, -0.02, "Truth: ERA5 (interim). GFS dewpoint error cut by 78%; "
             "ECMWF already near-unbiased, correction is small there.",
             fontsize=10, color="#555555")
    save(fig, "02_raw_vs_corrected.png")


# ---------- 03: bias by season (measured, Phase 0) ----------
def bias_by_season():
    df = pd.read_csv(ROOT / "outputs" / "phase0_raw_scores.csv")
    sub = df[(df.point == "delhi_safdarjung") & (df.lead_hours == 24)
             & (df.variable == "temperature_2m")
             & (df.season != "all") & (df.model != "persistence")]
    seasons = ["winter", "pre_monsoon", "monsoon", "post_monsoon"]
    names = ["Winter\n(Jan–Feb)", "Pre-monsoon\n(Mar–May)", "Monsoon\n(Jun–Sep)", "Post-monsoon\n(Oct–Dec)"]
    gfs = [sub[(sub.model == "gfs_seamless") & (sub.season == s)].bias.iloc[0] for s in seasons]
    ecm = [sub[(sub.model == "ecmwf_ifs025") & (sub.season == s)].bias.iloc[0] for s in seasons]
    x = np.arange(len(seasons))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(x - 0.2, gfs, 0.4, color=COLORS["gfs"], label="GFS")
    ax.bar(x + 0.2, ecm, 0.4, color=COLORS["ecmwf"], label="ECMWF")
    ax.axhline(0, color="black", lw=1)
    for i, v in enumerate(gfs):
        ax.text(i - 0.2, v + 0.12, f"+{v:.1f}°C", ha="center", fontweight="bold")
    ax.set_xticks(x, names)
    ax.set_ylabel("Temperature bias (°C)  —  forecast minus actual")
    ax.set_title("GFS runs ~4 °C too warm for Delhi in every season (measured, 2024)",
                 fontweight="bold")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.text(0.01, -0.02, "Safdarjung, +24 h forecasts vs ERA5 (interim truth). "
             "Consistent bias = correctable bias — this is what our model removes.",
             fontsize=10, color="#555555")
    save(fig, "03_bias_by_season.png")


# ---------- 04: projection with more years (ESTIMATE) ----------
def projection():
    df = pd.read_csv(ROOT / "outputs" / "learning_curve.csv")
    g = df[(df.job_id == "mos-delhi_safdarjung-temperature_2m-24h-gfs_seamless")
           & (df.status == "done")].sort_values("n_train")
    years_measured = g.n_train / 8760  # hourly rows -> years
    # simple diminishing-returns fit: mae = a + b / sqrt(n)
    x = g.n_train.to_numpy(float)
    y = g.mae.to_numpy(float)
    A = np.vstack([np.ones_like(x), 1 / np.sqrt(x)]).T
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    future_years = np.array([0.2, 0.5, 1, 1.5, 2, 3, 4, 5])
    future_n = future_years * 8760
    pred = coef[0] + coef[1] / np.sqrt(future_n)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.plot(years_measured, y, "o", ms=10, color=COLORS["gfs"], label="Measured (2024 data)")
    ax.plot(future_years, pred, "--", lw=2.5, color=COLORS["gfs"], alpha=0.7,
            label="Projected trend (estimate)")
    ax.axhline(g.mae_raw.iloc[0], ls=":", color="#888888", label="Raw GFS (no correction)")
    ax.set_xlabel("Years of training data")
    ax.set_ylabel("Test error, MAE (°C)")
    ax.set_title("ESTIMATE: GFS temperature accuracy with more training years",
                 fontweight="bold")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.text(0.01, -0.02, "Projection only — fitted to the 4 measured points, "
             "assumes diminishing returns. Not a measured result.",
             fontsize=10, color="#555555")
    save(fig, "04_projection_estimate.png")


if __name__ == "__main__":
    learning_curve()
    raw_vs_corrected()
    bias_by_season()
    projection()
