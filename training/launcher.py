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


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def git_pull() -> bool:
    """Pull the other laptop's claims/results. False if it failed."""
    if not (ROOT / ".git").exists():
        print("[sync] no .git here -- skipping git sync")
        return False
    r = _git("pull", "--rebase")
    if r.returncode != 0:
        print(f"[sync] pull failed: {r.stderr.strip()[:200]}")
        return False
    return True


def git_commit_push(shared_dir: Path, message: str) -> bool:
    """Commit claims/results/metrics and push; retry once after a pull.

    Only per-job files are committed (never registry.json or
    heartbeats -- see .gitignore), so two laptops pushing at the same
    time almost never conflict. Returns False if the push still fails
    after the retry (caller re-checks claim ownership).
    """
    if not (ROOT / ".git").exists():
        return False
    for sub in ("claims", "results", "metrics"):
        _git("add", str(shared_dir / sub))
    if _git("diff", "--cached", "--quiet").returncode == 0:
        return True  # nothing new to commit
    _git("commit", "-m", message)
    if _git("push").returncode == 0:
        print(f"[sync] pushed: {message}")
        return True
    print("[sync] push rejected -- pulling and retrying once")
    if git_pull() and _git("push").returncode == 0:
        print(f"[sync] pushed after pull: {message}")
        return True
    print("[sync] push still failing -- check git status on this laptop")
    return False


def claim_owner(registry: Registry, job_id: str) -> str | None:
    p = registry.dir / "claims" / f"{job_id}.claim"
    try:
        return json.loads(p.read_text()).get("worker")
    except (OSError, json.JSONDecodeError):
        return None


def reclaim_stale_claims(registry: Registry, worker: str,
                         timeout_seconds: float) -> list[str]:
    """Take back jobs whose claim is older than the timeout and has
    no result yet (the other laptop claimed but never finished --
    e.g. it is off). Returns reclaimed job ids. Claims owned by
    `worker` itself are never reclaimed."""
    reclaimed = []
    now = time.time()
    for p in (registry.dir / "claims").glob("*.claim"):
        job_id = p.stem
        if (registry.dir / "results" / f"{job_id}.json").exists():
            continue
        try:
            claim = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            claim = {}
        if claim.get("worker") == worker:
            continue
        claimed_at = claim.get("at") or p.stat().st_mtime
        if now - float(claimed_at) > timeout_seconds:
            p.unlink(missing_ok=True)
            reclaimed.append(job_id)
            print(f"[{worker}] reclaimed stale claim {job_id} "
                  f"(was {claim.get('worker')}, "
                  f"{int(now - float(claimed_at))}s old)")
    return reclaimed


def target_counts(registry: Registry, kind: str | None,
                  minimal: bool) -> dict:
    """Status counts over the jobs this launcher is responsible for."""
    entries = registry.load()
    counts = {"pending": 0, "running": 0, "done": 0, "failed": 0}
    for job_id, e in entries.items():
        if minimal and job_id not in MINIMAL_JOB_IDS:
            continue
        if kind and e.get("kind") != kind:
            continue
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    return counts


def run_one(registry: Registry, worker: str, kind: str | None,
            minimal: bool = False, sync: str = "none",
            claim_timeout_seconds: float = 900) -> bool:
    if sync == "git":
        git_pull()
    reclaimed = reclaim_stale_claims(registry, worker, claim_timeout_seconds)
    if reclaimed and sync == "git":
        git_commit_push(registry.dir,
                        f"reclaim stale claims by {worker}: {', '.join(reclaimed)}")
    job = registry.claim_next(worker, kind=kind,
                              job_ids=MINIMAL_JOB_IDS if minimal else None)
    if job is None:
        return False
    print(f"[{worker}] claimed {job.job_id}")
    if sync == "git":
        # Publish the claim immediately. If the other laptop claimed
        # the same job first, our push collides -- pull, re-check who
        # owns the claim file, and back off if we lost the race.
        if not git_commit_push(registry.dir, f"claim {job.job_id} by {worker}"):
            git_pull()
            if claim_owner(registry, job.job_id) != worker:
                print(f"[{worker}] lost race for {job.job_id} -- skipping")
                return True
    registry.heartbeat(worker, {"job_id": job.job_id, "phase": "starting",
                                "progress": 0.0, "host": socket.gethostname()})
    try:
        if job.kind == "mos":
            from training.train_mos import train_job
        elif job.kind == "pollution":
            from training.train_pollution import train_job
        else:
            from training.train_convgru import train_job
        summary = train_job(job, registry, worker)
        registry.finish(job.job_id, "done", summary)
        print(f"[{worker}] done {job.job_id}: {json.dumps(summary)[:200]}")
    except Exception as e:  # keep the queue moving; record the failure
        registry.finish(job.job_id, "failed", {"error": f"{type(e).__name__}: {e}"})
        print(f"[{worker}] FAILED {job.job_id}: {e}", file=sys.stderr)
    registry.heartbeat(worker, {"job_id": None, "phase": "idle", "progress": 0.0})
    if sync == "git":
        git_commit_push(registry.dir, f"result {job.job_id} by {worker}")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--worker", default=socket.gethostname(),
                    help="unique name for this laptop, e.g. laptop-a")
    ap.add_argument("--shared-dir", default="runs",
                    help="shared registry dir (LAN folder / synced folder / runs/)")
    ap.add_argument("--kind", choices=["mos", "convgru", "pollution"], default=None)
    ap.add_argument("--once", action="store_true", help="train one job then exit")
    ap.add_argument("--minimal", action="store_true",
                    help="bare minimum: only the 5 headline jobs "
                         "(Safdarjung temp+dewpoint, +24h, GFS+ECMWF, plus PM2.5)")
    ap.add_argument("--list", action="store_true", help="print job status and exit")
    ap.add_argument("--sync", choices=["none", "git"], default="none")
    ap.add_argument("--poll-seconds", type=int, default=30,
                    help="wait between queue checks when no job is pending")
    ap.add_argument("--claim-timeout-minutes", type=float, default=15,
                    help="take over a job claimed by another laptop if it "
                         "has no result after this many minutes "
                         "(default 15; MOS jobs take seconds)")
    args = ap.parse_args()

    registry = Registry(args.shared_dir)
    if args.list:
        for job_id, e in sorted(registry.load().items()):
            print(f"{e['status']:8s} {job_id}  worker={e.get('worker')}")
        return

    print(f"[{args.worker}] watching {Path(args.shared_dir).resolve()} "
          f"(kind={args.kind or 'all'})")
    while True:
        did = run_one(registry, args.worker, args.kind,
                      minimal=args.minimal, sync=args.sync,
                      claim_timeout_seconds=args.claim_timeout_minutes * 60)
        if args.once:
            break
        if not did:
            counts = target_counts(registry, args.kind, args.minimal)
            if counts["pending"] == 0 and counts["running"] == 0:
                print(f"[{args.worker}] all jobs finished "
                      f"(done={counts['done']}, failed={counts['failed']}) -- exiting")
                break
            registry.heartbeat(args.worker, {"job_id": None, "phase": "waiting",
                                             "progress": 0.0})
            print(f"[{args.worker}] {counts['running']} job(s) claimed by other "
                  f"laptop(s), none pending -- waiting {args.poll_seconds}s "
                  f"(stale claims are taken over after "
                  f"{args.claim_timeout_minutes:g} min)")
            time.sleep(args.poll_seconds)


if __name__ == "__main__":
    main()
