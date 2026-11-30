# Training on two RTX 4050 laptops (6 GB VRAM each)

## Can a 4050 with 6 GB do this?

Yes. The NCR grids are tiny — inner box ~14×14 cells at 9 km, halo
~30×30 at 0.25° — so the ConvGRU-lite in `training/train_convgru.py`
uses well under 2 GB VRAM with the settings in
`configs/train_low_vram.yaml` (AMP fp16, batch 8, gradient
accumulation ×2, 64-channel hidden state). Phase 1 MOS is CPU-only
LightGBM and trains in minutes per job on any laptop.

## How two laptops split the work

They do **not** train one model together (that needs multi-GPU DDP
over LAN — on Windows that's the fragile gloo backend, firewall
rules, identical environments, and zero benefit for a model this
small). Instead they split the **job list**:

- **MOS:** 112 jobs (7 points × 4 targets × 2 leads × 2 models).
- **ConvGRU:** 4 jobs (2 seeds × 2 folds) — the ensemble average of
  the seeds is the deliverable.

Both laptops run the same launcher against one shared `runs/`
folder. Each job is claimed atomically (an exclusive claim file), so
no job is ever trained twice, and if a laptop sleeps or crashes its
jobs simply stay `running` in the registry — delete its claim file
in `runs/claims/` to return the job to the queue. ConvGRU jobs also
checkpoint every epoch and resume automatically.

## One-time setup (each laptop)

```bat
git clone https://github.com/zorezing/ritu-weather
cd ritu-weather
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-train.txt
pip install torch --index-url https://download.pytorch.org/whl/cu121
python -c "import torch; print(torch.cuda.is_available())"   :: want True
python src\fetch_openmeteo.py --start 2024-01-01 --end 2024-12-31
```

## How the laptops sync: git (chosen setup)

The two laptops sync through the GitHub repo itself — no shared
folder needed. The launcher (with `--sync git`, already set in
`start_training.bat`) does this automatically:

1. `git pull` — sees the other laptop's claims and finished jobs.
2. Claims a job, then **commits and pushes the claim immediately**.
   If both laptops grabbed the same job, the loser's push collides;
   it pulls, sees the claim is owned by the other laptop, and backs
   off. No job ever trains twice.
3. Trains, then commits and pushes the result + metrics.

Only per-job files sync (`runs/claims/`, `runs/results/`,
`runs/metrics/`). `runs/registry.json` (a local cache) and
`runs/status/` heartbeats are gitignored — committing those would
cause constant conflicts. Trained models (`models/`) and data
(`data/`) also stay local to each laptop.

**One-time git setup on each laptop** (after installing
[Git for Windows](https://git-scm.com/download/win)):

```bat
git clone https://github.com/zorezing/ritu-weather
cd ritu-weather
git config user.name "Your Name"
git config user.email "you@example.com"
```

The first `git push` (done for you by the launcher) opens Git
Credential Manager — sign in to GitHub once and it remembers.

**Dashboard with git sync:** live progress (heartbeats, every few
seconds) is per-laptop — your dashboard shows *your* laptop's
training live. The other laptop shows as `running` (from its claim
file) without a live progress bar. Its **finished** jobs appear
automatically: the dashboard auto-pulls git every 30 s
(`--sync git` in `start_dashboard.bat`), so a result the other
laptop pushes shows up on your screen within ~30 s, no manual pull.

Alternatives if you ever want true live cross-laptop progress:
point `--shared-dir` at a Windows shared folder on the same Wi-Fi
(`\\LAPTOP-A\ritu-runs`) or a OneDrive/Google Drive folder, with
`--sync none`.

## Daily use (one click)

- Double-click **`start_training.bat`** on each laptop. It uses your
  computer name as the worker name, claims the next job, trains,
  repeats. Close the window to stop.
- Double-click **`start_dashboard.bat`** on either laptop, then open
  http://localhost:8765 — or http://\<laptop-ip\>:8765 from the other
  laptop. You see both workers, what each is training, progress
  bars, live loss/MAE curves, GPU memory, and finished results vs
  the raw-model baselines. Refreshes every 5 seconds.

## VRAM budget (ConvGRU-lite, per laptop)

| Item | Approx. |
|---|---|
| Model + optimizer (AdamW) | ~0.3 GB |
| Activations (batch 8, 30×30 grid, AMP) | ~0.5–1 GB |
| CUDA context + fragmentation | ~0.5 GB |
| **Total** | **~1.5–2 GB of 6 GB** |

If you ever hit OOM: lower `batch_size` to 4 and raise `grad_accum`
to 4 in `configs/train_low_vram.yaml` (same effective batch).

## Troubleshooting

- **Job stuck `running`:** that laptop stopped mid-job. Delete
  `runs/claims/<job_id>.claim` and set its status back to `pending`
  in `runs/registry.json`; ConvGRU resumes from its last checkpoint.
- **`torch.cuda.is_available()` is False:** you installed the CPU
  wheel. Reinstall with the CUDA index URL above.
- **Dashboard shows a worker as stale:** its heartbeat is >2 min old
  — the laptop slept or the training window closed.
- **Both laptops must have the same code:** `git pull` on both
  before a training session.
