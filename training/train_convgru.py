"""Phase 4 ConvGRU-lite trainer, sized for an RTX 4050 with 6 GB VRAM.

The NCR inner box is only ~14x14 cells at 9 km (halo ~30x30 at
0.25 deg), so a small ConvGRU fits comfortably in 6 GB with:
- mixed precision (AMP fp16), batch 8, gradient accumulation x2
- 32-channel encoder, 64-channel ConvGRU hidden state
- gradient clipping, cosine LR, early stopping, best/last checkpoints
- resume from last checkpoint after a crash or laptop sleep

One job = one (seed, fold). Two laptops train different seeds/folds
at the same time; the ensemble average is the deliverable. True
multi-GPU DDP of a single model over LAN is possible but fragile on
Windows (gloo backend, firewall, identical environments) and gives
no extra throughput for a model this small -- job sharding does.

Data contract (produced by Phase 2 ERA5 prep, not yet built):
    data/era5_halo/dataset.npz with arrays
      X: float32 [N, T, C, H, W]  input sequences (standardized)
      Y: float32 [N, L, H, W]     targets per lead hour
      leads: int [L]              lead hours, e.g. [6, 12, 24, 48]
      fold: int [N]               chronological fold id per sample
If the file is missing the trainer exits with a clear message --
run Phase 2 data prep first (docs/PLAN_v2.md).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

from training.jobs import Job, Registry

ROOT = Path(__file__).resolve().parents[1]
TRAIN_CFG_PATH = ROOT / "configs" / "train_low_vram.yaml"
DATA_PATH = ROOT / "data" / "era5_halo" / "dataset.npz"
CKPT_DIR = ROOT / "models" / "convgru"


def _build_model(torch, nn, in_ch: int, cfg: dict, n_leads: int):
    class ConvGRUCell(nn.Module):
        def __init__(self, in_ch, hid):
            super().__init__()
            self.conv = nn.Conv2d(in_ch + hid, 3 * hid, 3, padding=1)

        def forward(self, x, h):
            z, r, n = self.conv(torch.cat([x, h], dim=1)).chunk(3, dim=1)
            z, r = torch.sigmoid(z), torch.sigmoid(r)
            n = torch.tanh(n * r)
            return (1 - z) * n + z * h

    class ConvGRULite(nn.Module):
        def __init__(self):
            super().__init__()
            ch, hid = cfg["encoder_channels"], cfg["hidden_channels"]
            self.encoder = nn.Sequential(
                nn.Conv2d(in_ch, ch, 3, padding=1), nn.GELU(),
                nn.Conv2d(ch, ch, 3, padding=1), nn.GELU())
            self.cell = ConvGRUCell(ch, hid)
            self.heads = nn.ModuleList(
                [nn.Conv2d(hid, 1, 1) for _ in range(n_leads)])

        def forward(self, x):  # x: [B, T, C, H, W]
            h = None
            for t in range(x.size(1)):
                e = self.encoder(x[:, t])
                if h is None:
                    h = torch.zeros(x.size(0), self.cell.conv.out_channels // 3,
                                    *e.shape[-2:], device=x.device, dtype=e.dtype)
                h = self.cell(e, h)
            return torch.stack([head(h)[:, 0] for head in self.heads], dim=1)

    return ConvGRULite()


def train_job(job: Job, registry: Registry, worker: str) -> dict:
    try:
        import torch
        from torch import nn
        from torch.utils.data import DataLoader, TensorDataset
    except ImportError as e:
        raise RuntimeError(
            "PyTorch is not installed. Install the CUDA build for your "
            "4050: see requirements-train.txt (pytorch.org index URL).") from e

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"{DATA_PATH} not found. Phase 2 ERA5 halo data prep has not "
            "run yet -- build the dataset first (docs/PLAN_v2.md Phase 2), "
            "then re-run this job.")

    cfg = yaml.safe_load(TRAIN_CFG_PATH.read_text())["convgru"]
    torch.manual_seed(job.params["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"

    data = np.load(DATA_PATH)
    X, Y, fold = data["X"], data["Y"], data["fold"]
    val_mask = fold == job.params["fold"]
    train_ds = TensorDataset(torch.from_numpy(X[~val_mask]),
                             torch.from_numpy(Y[~val_mask]))
    val_ds = TensorDataset(torch.from_numpy(X[val_mask]),
                           torch.from_numpy(Y[val_mask]))
    train_dl = DataLoader(train_ds, batch_size=cfg["batch_size"], shuffle=True,
                          num_workers=cfg["num_workers"], drop_last=True)
    val_dl = DataLoader(val_ds, batch_size=cfg["batch_size"],
                        num_workers=cfg["num_workers"])

    model = _build_model(torch, nn, X.shape[2], cfg, Y.shape[1]).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=cfg["epochs"])
    scaler = torch.amp.GradScaler(enabled=cfg["amp"] and device == "cuda")
    loss_fn = nn.L1Loss()  # MAE -- matches the Gate 3 metric

    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    last_ckpt = CKPT_DIR / f"{job.job_id}_last.pt"
    best_ckpt = CKPT_DIR / f"{job.job_id}_best.pt"
    start_epoch, best_val = 0, float("inf")
    if last_ckpt.exists():
        ck = torch.load(last_ckpt, map_location=device)
        model.load_state_dict(ck["model"]); opt.load_state_dict(ck["opt"])
        start_epoch, best_val = ck["epoch"] + 1, ck["best_val"]

    stale = 0
    for epoch in range(start_epoch, cfg["epochs"]):
        model.train()
        opt.zero_grad()
        for i, (xb, yb) in enumerate(train_dl):
            xb, yb = xb.to(device), yb.to(device)
            with torch.amp.autocast(device_type=device,
                                    enabled=cfg["amp"] and device == "cuda"):
                loss = loss_fn(model(xb), yb) / cfg["grad_accum"]
            scaler.scale(loss).backward()
            if (i + 1) % cfg["grad_accum"] == 0:
                scaler.unscale_(opt)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt); scaler.update(); opt.zero_grad()
            if i % 20 == 0:
                registry.heartbeat(worker, {
                    "job_id": job.job_id, "phase": "training",
                    "progress": (epoch + i / max(1, len(train_dl))) / cfg["epochs"],
                    "detail": f"epoch {epoch} batch {i}/{len(train_dl)}",
                    "gpu_mem_gb": (round(torch.cuda.max_memory_allocated() / 1e9, 2)
                                   if device == "cuda" else None)})
        sched.step()

        model.eval()
        vals = []
        with torch.no_grad():
            for xb, yb in val_dl:
                with torch.amp.autocast(device_type=device,
                                        enabled=cfg["amp"] and device == "cuda"):
                    vals.append(loss_fn(model(xb.to(device)), yb.to(device)).item())
        val_mae = float(np.mean(vals))
        registry.append_metric(job.job_id, {"epoch": epoch, "val_mae": val_mae})
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(),
                    "epoch": epoch, "best_val": min(best_val, val_mae)}, last_ckpt)
        if val_mae < best_val:
            best_val, stale = val_mae, 0
            torch.save({"model": model.state_dict(), "epoch": epoch,
                        "val_mae": val_mae}, best_ckpt)
        else:
            stale += 1
            if stale >= cfg["patience"]:
                break

    return {"best_val_mae": best_val, "epochs_run": epoch + 1,
            "device": device, "checkpoint": str(best_ckpt)}
