"""Job definitions, deterministic sharding, and the shared run registry.

Two laptops train at the same time by claiming different jobs from one
shared `runs/` directory (a LAN-shared folder, OneDrive/Google Drive
folder, or a git-synced folder -- see docs/TRAINING_2LAPTOP.md).

Layout inside the shared dir:
    registry.json          job list + status (source of truth)
    claims/<job_id>.claim  atomic claim files (O_EXCL create)
    status/<worker>.json   per-worker heartbeat (current job, progress)
    metrics/<job_id>.jsonl per-epoch / per-round metrics
    results/<job_id>.json  final summary per job

Sharding is deterministic: `shard_jobs(jobs, num_shards, shard_id)`
always returns the same partition, and the union of all shards is the
full job list with no overlap (tested in tests/test_sharding.py).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "delhi_ncr.yaml"

# Bare-minimum set: headline point, two targets, +24 h, both models,
# plus one pollution job. Train only these when you want a quick
# sanity result instead of the full sweep (launcher --minimal).
MINIMAL_JOB_IDS = [
    f"mos-delhi_safdarjung-{target}-24h-{model}"
    for target in ("temperature_2m", "dew_point_2m")
    for model in ("gfs_seamless", "ecmwf_ifs025")
] + ["pollution-delhi_safdarjung-pm2_5-24h"]

MOS_TARGETS = ["temperature_2m", "dew_point_2m", "relative_humidity_2m",
               "precipitation"]
MOS_MODELS = ["gfs_seamless", "ecmwf_ifs025"]
MOS_LEADS = [24, 48]
CONVGRU_SEEDS = [0, 1]
CONVGRU_FOLDS = [0, 1]


@dataclass
class Job:
    job_id: str
    kind: str                      # "mos" | "convgru"
    params: dict = field(default_factory=dict)
    status: str = "pending"        # pending|running|done|failed
    worker: str | None = None
    claimed_at: float | None = None
    finished_at: float | None = None
    summary: dict = field(default_factory=dict)


def load_points() -> list[dict]:
    return yaml.safe_load(CONFIG_PATH.read_text())["points"]


def all_jobs() -> list[Job]:
    jobs: list[Job] = []
    for point in load_points():
        for target in MOS_TARGETS:
            for lead in MOS_LEADS:
                for model in MOS_MODELS:
                    jobs.append(Job(
                        job_id=f"mos-{point['name']}-{target}-{lead}h-{model}",
                        kind="mos",
                        params={"point": point["name"], "target": target,
                                "lead_hours": lead, "model": model},
                    ))
    for seed in CONVGRU_SEEDS:
        for fold in CONVGRU_FOLDS:
            jobs.append(Job(
                job_id=f"convgru-seed{seed}-fold{fold}",
                kind="convgru",
                params={"seed": seed, "fold": fold},
            ))
    for point in load_points():
        jobs.append(Job(
            job_id=f"pollution-{point['name']}-pm2_5-24h",
            kind="pollution",
            params={"point": point["name"], "lead_hours": 24},
        ))
    return jobs


def shard_jobs(jobs: list[Job], num_shards: int, shard_id: int) -> list[Job]:
    """Deterministic round-robin partition; shards never overlap."""
    if not 0 <= shard_id < num_shards:
        raise ValueError(f"shard_id {shard_id} out of range for {num_shards} shards")
    ordered = sorted(jobs, key=lambda j: j.job_id)
    return [j for i, j in enumerate(ordered) if i % num_shards == shard_id]


class Registry:
    """Shared job registry backed by files in `shared_dir`."""

    def __init__(self, shared_dir: str | Path):
        self.dir = Path(shared_dir)
        for sub in ("claims", "status", "metrics", "results"):
            (self.dir / sub).mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "registry.json"
        if not self.path.exists():
            self.save({j.job_id: asdict(j) for j in all_jobs()})

    def load(self) -> dict[str, dict]:
        """Job status, derived so git sync works across laptops.

        `registry.json` is only a local cache (gitignored). The files
        that actually sync via git -- claims/<job>.claim and
        results/<job>.json -- are overlaid on top and win, so after a
        `git pull` a laptop immediately sees the other laptop's claims
        and finished jobs even with a stale local cache.
        """
        data = {j.job_id: asdict(j) for j in all_jobs()}
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                saved = {}
            for job_id, entry in saved.items():
                if job_id in data:
                    data[job_id].update(entry)
        for p in (self.dir / "claims").glob("*.claim"):
            if p.stem in data and data[p.stem]["status"] == "pending":
                try:
                    claim = json.loads(p.read_text())
                except json.JSONDecodeError:
                    claim = {}
                data[p.stem].update(status="running",
                                    worker=claim.get("worker"),
                                    claimed_at=claim.get("at"))
        for p in (self.dir / "results").glob("*.json"):
            if p.stem in data:
                try:
                    summary = json.loads(p.read_text())
                except json.JSONDecodeError:
                    continue
                data[p.stem].update(
                    status="failed" if "error" in summary else "done",
                    summary=summary)
        return data

    def save(self, data: dict[str, dict]) -> None:
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True))
        os.replace(tmp, self.path)

    def claim_next(self, worker: str, kind: str | None = None,
                   job_ids: list[str] | None = None) -> Job | None:
        """Atomically claim the next pending job for `worker`."""
        data = self.load()
        for job_id in sorted(data):
            entry = data[job_id]
            if entry["status"] != "pending":
                continue
            if kind and entry["kind"] != kind:
                continue
            if job_ids is not None and job_id not in job_ids:
                continue
            claim = self.dir / "claims" / f"{job_id}.claim"
            try:
                fd = os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                continue  # another worker grabbed it first
            with os.fdopen(fd, "w") as f:
                f.write(json.dumps({"worker": worker, "at": time.time()}))
            entry.update(status="running", worker=worker, claimed_at=time.time())
            self.save(data)
            return Job(**entry)
        return None

    def finish(self, job_id: str, status: str, summary: dict) -> None:
        data = self.load()
        if job_id in data:
            data[job_id].update(status=status, finished_at=time.time(),
                                summary=summary)
            self.save(data)
        (self.dir / "results" / f"{job_id}.json").write_text(
            json.dumps(summary, indent=2))

    def heartbeat(self, worker: str, state: dict) -> None:
        state = {**state, "worker": worker, "updated_at": time.time()}
        (self.dir / "status" / f"{worker}.json").write_text(json.dumps(state))

    def append_metric(self, job_id: str, record: dict) -> None:
        record = {**record, "at": time.time()}
        with open(self.dir / "metrics" / f"{job_id}.jsonl", "a") as f:
            f.write(json.dumps(record) + "\n")

    def state(self) -> dict:
        """Everything the dashboard needs, in one dict."""
        workers = {}
        for p in sorted((self.dir / "status").glob("*.json")):
            try:
                workers[p.stem] = json.loads(p.read_text())
            except json.JSONDecodeError:
                pass
        metrics = {}
        for p in sorted((self.dir / "metrics").glob("*.jsonl")):
            lines = p.read_text().strip().splitlines()
            parsed = []
            for line in lines:
                try:
                    parsed.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
            metrics[p.stem] = parsed
        return {"jobs": self.load(), "workers": workers, "metrics": metrics}
