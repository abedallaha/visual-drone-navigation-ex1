#!/usr/bin/env bash
set -euo pipefail

# Full pipeline. Requires the two MP4 files under data/raw/.
# 0017 is used as the reference/preprocessing flight; only its stable 120 m
# segment is used. 0019 is used as the query/testing flight.

python -m visual_nav.cli preprocess \
  --video data/raw/DJI_20260427152226_0017_D.MP4 \
  --srt data/raw/DJI_20260427152226_0017_D.SRT \
  --out-dir outputs/reference_0017_120m \
  --sample-hz 1 \
  --camera-angle-deg 45 \
  --min-alt-m 110

python -m visual_nav.cli navigate \
  --reference-dir outputs/reference_0017_120m \
  --query-video data/raw/DJI_20260427152735_0019_D.MP4 \
  --query-srt data/raw/DJI_20260427152735_0019_D.SRT \
  --out-dir outputs/navigation_0019_50m \
  --sample-hz 1 \
  --camera-angle-deg 45 \
  --min-matches 14 \
  --min-score 0.15

python -m visual_nav.cli evaluate-navigation \
  --estimated-csv outputs/navigation_0019_50m/estimated_path.csv \
  --out-dir outputs/navigation_0019_50m/evaluation \
  --error-col center_interpolated
