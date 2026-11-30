"""ritu-weather workflow flowchart (presentation diagram).

Draws the project pipeline in the same visual style as published
forecast-system workflow diagrams: inputs -> correction ->
products -> verification & delivery.

Usage:  python src/flowchart.py
Output: outputs/presentation/05_ritu_workflow.png
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "presentation" / "05_ritu_workflow.png"
OUT.parent.mkdir(parents=True, exist_ok=True)

NAVY = "#14324f"
BOXES = {
    "blue": ("#eaf2f8", "#2471a3"),
    "orange": ("#fdf2e3", "#d4820a"),
    "peach": ("#fdeee6", "#c65d21"),
    "yellow": ("#fef9e7", "#b7950b"),
    "green": ("#eafaf1", "#1e8449"),
    "dark": (NAVY, NAVY),
}


def box(ax, x, y, w, h, title, lines, style="blue", title_color=None):
    face, edge = BOXES[style]
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.25",
        facecolor=face, edgecolor=edge, lw=1.6))
    tc = title_color or ("white" if style == "dark" else edge)
    bc = "white" if style == "dark" else "#1a1a1a"
    ax.text(x + w / 2, y + h - 0.42, title, ha="center", va="center",
            fontsize=12.5, fontweight="bold", color=tc)
    for i, line in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.95 - i * 0.38, line, ha="center",
                va="center", fontsize=10.5, color=bc)


def arrow(ax, x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=16,
        color="#5d6d7e", lw=1.6, shrinkA=2, shrinkB=2))


def main():
    fig, ax = plt.subplots(figsize=(14, 9))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 9)
    ax.axis("off")

    # title bar
    ax.add_patch(FancyBboxPatch(
        (0.3, 8.0), 13.4, 0.85, boxstyle="round,pad=0.02,rounding_size=0.25",
        facecolor=NAVY, edgecolor=NAVY))
    ax.text(7, 8.55, "RITU-WEATHER FORECASTING & DECISION-SUPPORT WORKFLOW",
            ha="center", va="center", fontsize=15, fontweight="bold", color="white")
    ax.text(7, 8.2, "Data collection → local bias correction → decision products → verification & delivery",
            ha="center", va="center", fontsize=10.5, color="#aed6f1")

    # row 1: inputs
    box(ax, 0.3, 6.2, 4.2, 1.5, "GLOBAL MODELS",
        ["GFS + ECMWF past forecasts", "Open-Meteo Previous Runs · +24 h / +48 h"], "blue")
    box(ax, 4.9, 6.2, 4.2, 1.5, "GROUND TRUTH",
        ["IMD weather · CPCB PM2.5 measurements", "ERA5 / CAMS as interim stand-ins"], "orange")
    box(ax, 9.5, 6.2, 4.2, 1.5, "LOCAL CONTEXT",
        ["7 NCR points (Safdarjung headline)", "Hour · season · elevation features"], "peach")

    # row 2: correction
    box(ax, 3.4, 4.55, 7.2, 1.35, "LOCAL BIAS CORRECTION (MOS)",
        ["LightGBM residual models — learn each global model's Delhi-specific error",
         "Train Jan–Sep 2024 · validate Oct–Nov · split across 2 laptops via git"], "yellow")

    # row 3: products
    box(ax, 0.3, 2.75, 4.2, 1.45, "CORRECTED FORECASTS",
        ["Temperature · dewpoint · wind · rain", "Per NCR point, +24 h / +48 h"], "blue")
    box(ax, 4.9, 2.75, 4.2, 1.45, "DECISION PRODUCTS",
        ["Fog risk · heat stress (heat index)", "PM2.5 / AQI per area, not city-average"], "green")
    box(ax, 9.5, 2.75, 4.2, 1.45, "LEARNING CURVE",
        ["Accuracy recorded as training data grows", "Graphs + CSV regenerated every run"], "orange")

    # row 4: verify & deliver
    box(ax, 0.3, 0.75, 6.6, 1.5, "VERIFY — PUBLISHED SCORECARD",
        ["December test vs IMD/CPCB: raw vs corrected, always shown",
         "Gates: ConvGRU only if it beats MOS by ≥5%"], "blue")
    box(ax, 7.1, 0.75, 6.6, 1.5, "DELIVER — WHERE PEOPLE ARE",
        ["WhatsApp alerts · phone widgets · live dashboard",
         "Plain words: “fog till 9 am · AQI severe tomorrow”"], "dark")

    # arrows: inputs -> correction
    arrow(ax, 2.4, 6.2, 5.2, 5.9)
    arrow(ax, 7.0, 6.2, 7.0, 5.92)
    arrow(ax, 11.6, 6.2, 8.8, 5.9)
    # correction -> products
    arrow(ax, 5.2, 4.55, 2.4, 4.22)
    arrow(ax, 7.0, 4.55, 7.0, 4.22)
    arrow(ax, 8.8, 4.55, 11.6, 4.22)
    # products -> verify/deliver
    arrow(ax, 2.4, 2.75, 3.6, 2.27)
    arrow(ax, 7.0, 2.75, 5.6, 2.27)
    arrow(ax, 11.6, 2.75, 10.4, 2.27)
    arrow(ax, 7.0, 2.75, 8.4, 2.27)

    fig.tight_layout()
    fig.savefig(OUT, dpi=150, bbox_inches="tight")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
