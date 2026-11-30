"""Learning-curve recorder: test scores as training data grows.

Trains the bare-minimum jobs with increasing amounts of training
data (train cutoffs Apr/Jun/Aug/Oct 2024) against a FIXED test set
(Dec 2024), so every score is directly comparable. Each run is
recorded with its train size, test metrics, baseline metrics, and a
snapshot of which data files existed at the time -- so the record
also shows what was trainable on incomplete data.

Outputs:
    runs/metrics/learning_curve.jsonl  append-only record (git-syncs)
    outputs/learning_curve.csv         same records, spreadsheet-ready
    outputs/learning_curve.md          summary table
    outputs/learning_curve.png         MAE vs training-set size graph

Usage:
    python -m training.learning_curve --shared-dir runs
    python -m training.learning_curve --shared-dir runs --plot-only

Re-running appends new records (e.g. after more data lands on a
laptop); the CSV/MD/PNG are regenerated from the full record.
"""

from __future__ import annotations

import argparse
import json
import socket
from pathlib import Path

import pandas as pd

from training.jobs import MINIMAL_JOB_IDS, Job, Registry, all_jobs

ROOT = Path(__file__).resolve().parents[1]
CUTOFFS = ["2024-04-01", "2024-06-01", "2024-08-01", "2024-10-01"]


def val_end_for(cutoff: str) -> str:
    end = pd.Timestamp(cutoff) + pd.DateOffset(months=2)
    return min(end, pd.Timestamp("2024-12-01")).strftime("%Y-%m-%d")


def data_snapshot() -> dict:
    snap = {}
    for sub, pattern in [("openmeteo", "previous_runs_*.csv.gz"),
                         ("openmeteo", "archive_*.csv.gz"),
                         ("airquality", "cams_*.csv.gz"),
                         ("cpcb", "cpcb_*.csv")]:
        files = sorted(p.name for p in (ROOT / "data" / sub).glob(pattern))
        snap[f"{sub}:{pattern}"] = files
    return snap


def run_curve(shared_dir: str, worker: str) -> list[dict]:
    registry = Registry(shared_dir)
    jobs = {j.job_id: j for j in all_jobs()}
    records = []
    for job_id in MINIMAL_JOB_IDS:
        job = jobs[job_id]
        for cutoff in CUTOFFS:
            print(f"[{worker}] {job_id} train<{cutoff}")
            try:
                if job.kind == "mos":
                    from training.train_mos import train_job
                elif job.kind == "pollution":
                    from training.train_pollution import train_job
                else:
                    continue
                summary = train_job(job, registry, worker,
                                    train_end=cutoff, val_end=val_end_for(cutoff))
                status = "done"
            except FileNotFoundError as e:
                summary, status = {"error": str(e)}, "skipped_no_data"
            record = {"job_id": job_id, "kind": job.kind,
                      "train_end": cutoff, "val_end": val_end_for(cutoff),
                      "status": status, "worker": worker,
                      "data_snapshot": data_snapshot(), **summary}
            records.append(record)
            registry.append_metric("learning_curve", record)
    return records


def load_records(shared_dir: str) -> pd.DataFrame:
    path = Path(shared_dir) / "metrics" / "learning_curve.jsonl"
    if not path.exists():
        return pd.DataFrame()
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return pd.DataFrame(rows)


def write_outputs(df: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = [c for c in ["job_id", "kind", "train_end", "n_train", "n_test",
                        "mae", "mae_raw", "mae_persistence", "rmse", "bias",
                        "best_iteration", "truth", "status", "worker", "at"]
            if c in df.columns]
    df[cols].to_csv(out_dir / "learning_curve.csv", index=False)

    done = df[df.status == "done"] if "status" in df else df
    lines = [
        "# Learning curve — test score vs training-data size",
        "",
        "Bare-minimum jobs retrained with increasing training data;",
        "test set fixed (Dec 2024) so scores are comparable. Truth:",
        "ERA5-interim for MOS, CAMS-interim for PM2.5 (see Gate 0).",
        "Full record: `learning_curve.csv` / `runs/metrics/learning_curve.jsonl`.",
        "",
        "| job | train < | n_train | MAE | baseline MAE | bias |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in done.sort_values(["job_id", "train_end"]).iterrows():
        base = r.get("mae_raw", r.get("mae_persistence"))
        lines.append(f"| {r.job_id} | {r.train_end} | {int(r.n_train)} | "
                     f"{r.mae:.2f} | {base:.2f} | {r.bias:+.2f} |")
    lines.append("")
    (out_dir / "learning_curve.md").write_text("\n".join(lines))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed -- skipping graph")
        return
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharex=True)
    for ax, kind, title in [(axes[0], "mos", "MOS (temp/dewpoint, °C)"),
                            (axes[1], "pollution", "PM2.5 (µg/m³)")]:
        sub = done[done.kind == kind]
        for job_id, g in sub.groupby("job_id"):
            g = g.sort_values("n_train")
            ax.plot(g.n_train, g.mae, marker="o", label=job_id.replace("mos-delhi_safdarjung-", "").replace("pollution-delhi_safdarjung-", ""))
            base_col = "mae_raw" if kind == "mos" else "mae_persistence"
            if base_col in g:
                ax.axhline(g[base_col].iloc[0], linestyle="--", alpha=0.4)
        ax.set_title(title)
        ax.set_xlabel("training rows")
        ax.set_ylabel("Dec 2024 test MAE")
        ax.legend(fontsize=7)
        ax.grid(alpha=0.3)
    fig.suptitle("Learning curve: test MAE vs training-set size (dashed = baseline)")
    fig.tight_layout()
    fig.savefig(out_dir / "learning_curve.png", dpi=150)
    print(f"wrote {out_dir / 'learning_curve.png'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shared-dir", default="runs")
    ap.add_argument("--worker", default=socket.gethostname())
    ap.add_argument("--plot-only", action="store_true",
                    help="regenerate CSV/MD/PNG from existing records")
    args = ap.parse_args()

    if not args.plot_only:
        run_curve(args.shared_dir, args.worker)
    df = load_records(args.shared_dir)
    if df.empty:
        print("no learning-curve records yet")
        return
    write_outputs(df, ROOT / "outputs")
    done = df[df.status == "done"] if "status" in df else df
    print(done[["job_id", "train_end", "n_train", "mae"]].to_string(index=False))


if __name__ == "__main__":
    main()
