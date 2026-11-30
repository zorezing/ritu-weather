"""Shard partition guarantees for two-laptop training.

- Every job belongs to exactly one shard (no double training).
- The union of shards is the full job list (nothing dropped).
- Partition is deterministic (same result on both laptops).
- Claim files are exclusive: the second claim of a job fails.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from training.jobs import Registry, all_jobs, shard_jobs


def test_shards_partition_without_overlap():
    jobs = all_jobs()
    shards = [shard_jobs(jobs, 2, i) for i in range(2)]
    ids = [[j.job_id for j in s] for s in shards]
    assert set(ids[0]).isdisjoint(ids[1]), "shards overlap -- a job would train twice"
    assert set(ids[0]) | set(ids[1]) == {j.job_id for j in jobs}, "jobs dropped"
    assert shard_jobs(jobs, 2, 0) == shards[0], "partition not deterministic"


def test_claim_is_exclusive(tmp_path=None):
    import tempfile
    shared = tmp_path or Path(tempfile.mkdtemp())
    reg_a = Registry(shared)
    reg_b = Registry(shared)
    job_a = reg_a.claim_next("laptop-a", kind="mos")
    job_b = reg_b.claim_next("laptop-b", kind="mos")
    assert job_a is not None and job_b is not None
    assert job_a.job_id != job_b.job_id, "both laptops claimed the same job"


if __name__ == "__main__":
    test_shards_partition_without_overlap()
    test_claim_is_exclusive()
    print("sharding tests passed")
