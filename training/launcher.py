"""One-click training launcher for one laptop.

Claims pending jobs from the shared registry and trains them one by
one, heartbeating progress for the dashboard. Run the same command
on both laptops (different --worker names) and the job list splits
itself -- no job is ever trained twice.

Examples:
    python -m training.launcher --worker laptop-a
    python -m training.launcher --worker laptop-b --kind mos
    python -m training.launcher --worker laptop-a --once   # single job
    python -m training.launcher --list                     # status only

--sync git: before claiming, `git pull`; after each job, commit and
push runs/ (registry + metrics only, models stay local). Use this
when the shared dir is the git repo itself instead of a LAN folder.
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from training.jobs import MINIMAL_JOB_IDS, Registry

ROOT = Path(__file__).resolve().parents[1]


def git_sync(shared_dir: Path, push: bool) -> None:
    if not (ROOT / ".git").exists():
        print("[sync] no .git here -- skipping git sync")
        return
    try:
        if push:
            subprocess.run(["git", "add", str(shared_dir)], cwd=ROOT, check=True,
                           capture_output=True)
            subprocess.run(["git", "commit", "-m", "training runs update"],
                           cwd=ROOT, capture_output=True)
            subprocess.run(["git", "push"], cwd=ROOT, check=True, capture_output=True)
            print("[sync] pushed runs/")
        else:
            subprocess.run(["git", "pull", "--rebase"], cwd=ROOT, check=True,
                           capture_output=True)
            print("[sync] pulled")
    except subprocess.CalledProcessError as e:
        print(f"[sync] git sync failed (continuing): {e}")


def run_one(registry: Registry, worker: str, kind: str | None,
            minimal: bool = False) -> bool:
    job = registry.claim_next(worker, kind=kind,
                              job_ids=MINIMAL_JOB_IDS if minimal else None)
    if job is None:
        return False
    print(f"[{worker}] claimed {job.job_id}")
    registry.heartbeat(worker, {"job_id": job.job_id, "phase": "starting",
                                "progress": 0.0, "host": socket.gethostname()})
    try:
        if job.kind == "mos":
            from training.train_mos import train_job
        else:
            from training.train_convgru import train_job
        summary = train_job(job, registry, worker)
        registry.finish(job.job_id, "done", summary)
        print(f"[{worker}] done {job.job_id}: {json.dumps(summary)[:200]}")
    except Exception as e:  # keep the queue moving; record the failure
        registry.finish(job.job_id, "failed", {"error": f"{type(e).__name__}: {e}"})
        print(f"[{worker}] FAILED {job.job_id}: {e}", file=sys.stderr)
    registry.heartbeat(worker, {"job_id": None, "phase": "idle", "progress": 0.0})
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--worker", default=socket.gethostname(),
                    help="unique name for this laptop, e.g. laptop-a")
    ap.add_argument("--shared-dir", default="runs",
                    help="shared registry dir (LAN folder / synced folder / runs/)")
    ap.add_argument("--kind", choices=["mos", "convgru"], default=None)
    ap.add_argument("--once", action="store_true", help="train one job then exit")
    ap.add_argument("--minimal", action="store_true",
                    help="bare minimum: only the 4 headline jobs "
                         "(Safdarjung temp+dewpoint, +24h, GFS+ECMWF)")
    ap.add_argument("--list", action="store_true", help="print job status and exit")
    ap.add_argument("--sync", choices=["none", "git"], default="none")
    ap.add_argument("--poll-seconds", type=int, default=30,
                    help="wait between queue checks when no job is pending")
    args = ap.parse_args()

    registry = Registry(args.shared_dir)
    if args.list:
        for job_id, e in sorted(registry.load().items()):
            print(f"{e['status']:8s} {job_id}  worker={e.get('worker')}")
        return

    print(f"[{args.worker}] watching {Path(args.shared_dir).resolve()} "
          f"(kind={args.kind or 'all'})")
    while True:
        if args.sync == "git":
            git_sync(Path(args.shared_dir), push=False)
        did = run_one(registry, args.worker, args.kind, minimal=args.minimal)
        if args.sync == "git" and did:
            git_sync(Path(args.shared_dir), push=True)
        if args.once:
            break
        if not did:
            registry.heartbeat(args.worker, {"job_id": None, "phase": "waiting",
                                             "progress": 0.0})
            print(f"[{args.worker}] no pending jobs -- waiting {args.poll_seconds}s")
            time.sleep(args.poll_seconds)


if __name__ == "__main__":
    main()
