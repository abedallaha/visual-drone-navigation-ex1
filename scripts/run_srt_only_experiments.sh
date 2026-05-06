#!/usr/bin/env bash
set -euo pipefail

python -m visual_nav.cli run-air3-srt \
  --srt-120m data/raw/DJI_20260427152226_0017_D.SRT \
  --srt-50m data/raw/DJI_20260427152735_0019_D.SRT \
  --out-dir outputs/final_results \
  --sample-hz 1 \
  --camera-angle-deg 45 \
  --min-alt-120m 110
