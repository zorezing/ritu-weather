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

## Pick how the laptops share the queue

Both laptops must point `--shared-dir` at the **same** folder:

1. **Windows shared folder** on the same Wi-Fi (best): share a folder
   on laptop A, use `\\LAPTOP-A\ritu-runs` on laptop B.
2. **OneDrive / Google Drive folder** synced on both (simplest).
3. **Git sync:** keep `runs/` in the repo and add `--sync git` to the
   launcher — it pulls before claiming and pushes after each job.

Edit `SHARED=` in `start_training.bat` / `start_dashboard.bat` if
you use option 1 or 2.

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
