"""Training package for ritu-weather.

Designed for two modest laptops (RTX 4050, 6 GB VRAM each):
- Phase 1 LightGBM MOS jobs shard by (point, target, lead, model) and
  train on CPU in minutes.
- Phase 4 ConvGRU-lite is sized for 6 GB VRAM (AMP + gradient
  accumulation) and shards by (seed, fold).
- Both laptops pull jobs from one shared registry (`runs/`), so work
  is split automatically with no duplicated training. See
  docs/TRAINING_2LAPTOP.md.
"""
