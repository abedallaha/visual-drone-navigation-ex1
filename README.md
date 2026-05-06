# Visual Drone Navigation — DJI Air 3 Optical Navigation Assignment

This repository is a complete, documented solution for the course assignment in **Navigation Algorithms and Position Estimation**.

The selected dataset is the last option from the assignment list:

- DJI Air 3, `0017`: 120 m @ 45 degrees.
- DJI Air 3, `0019`: 50 m @ 45 degrees.
- Original files include SRT telemetry.

The goal is to preprocess a reference drone flight with video + telemetry + GNSS, and then support a GNSS-denied navigation stage where a new video stream is localized visually and the geographic coordinate of the video center point is estimated.

---

## Key idea

The project has two connected parts:

1. **Preliminary required experiment**
   - Runs with only the provided SRT files.
   - Parses DJI telemetry.
   - Computes the projected ground coordinate of the video-center ray using the 45-degree camera angle.
   - Compares the projected center path with the captured drone GNSS path.
   - Exports CSV, KML, plots, and metrics.

2. **Full visual navigation design and implementation**
   - Preprocesses a reference MP4 video into keyframes and visual descriptors.
   - Runs a query video without using query GNSS for matching.
   - Estimates video-center coordinates by image matching to the reference database.
   - Uses query SRT only for evaluation if available.

---

## Important assumption

The DJI Air 3 SRT files contain frame timing, GNSS coordinates, altitude, focal length, and camera metadata, but they do **not** include drone yaw or gimbal yaw.

Therefore, in the SRT-only preliminary experiment, the camera's horizontal forward direction is estimated from **course-over-ground**, i.e. the bearing between consecutive GNSS samples.

This is not hidden. It is documented as a limitation in `docs/algorithm_design.md`.

---

## Repository structure

```text
visual-drone-navigation-ex1/
├── README.md
├── requirements.txt
├── pyproject.toml
├── data/
│   ├── README.md
│   └── raw/
│       ├── DJI_20260427152226_0017_D.SRT
│       └── DJI_20260427152735_0019_D.SRT
├── docs/
│   ├── literature_review.md
│   ├── algorithm_design.md
│   └── presentation_notes.md
├── scripts/
│   ├── run_srt_only_experiments.sh
│   └── run_air3_full_pipeline.sh
├── src/
│   └── visual_nav/
│       ├── cli.py
│       ├── srt_parser.py
│       ├── geo.py
│       ├── projection.py
│       ├── preprocessing.py
│       ├── navigation.py
│       ├── evaluation.py
│       ├── export.py
│       └── plotting.py
└── outputs/
```

---

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .
```

Alternative without editable install:

```bash
pip install -r requirements.txt
export PYTHONPATH=src
```

---

## Data placement

The SRT files should be here:

```text
data/raw/DJI_20260427152226_0017_D.SRT
data/raw/DJI_20260427152735_0019_D.SRT
```

For the full video pipeline, also place the MP4 files here:

```text
data/raw/DJI_20260427152226_0017_D.MP4
data/raw/DJI_20260427152735_0019_D.MP4
```

MP4/DAT files are ignored by Git because they are large.

---

## Run the required SRT-only experiment

From the repository root:

```bash
bash scripts/run_srt_only_experiments.sh
```

Equivalent command:

```bash
python -m visual_nav.cli run-air3-srt \
  --srt-120m data/raw/DJI_20260427152226_0017_D.SRT \
  --srt-50m data/raw/DJI_20260427152735_0019_D.SRT \
  --out-dir outputs/final_results \
  --sample-hz 1 \
  --camera-angle-deg 45 \
  --min-alt-120m 110
```

Why `--min-alt-120m 110`?

The `0017` video starts while the drone is still climbing, so the stable 120 m experiment keeps only records where `rel_alt >= 110 m`.

---

## Outputs from the SRT-only experiment

The command creates:

```text
outputs/final_results/
├── telemetry_raw_0017_120m_stable.csv
├── telemetry_projected_0017_120m_stable.csv
├── projection_errors_0017_120m_stable.csv
├── captured_drone_path_0017_120m_stable.kml
├── projected_center_path_0017_120m_stable.kml
├── projection_paths_0017_120m_stable.png
├── projection_offset_0017_120m_stable.png
├── projection_error_0017_120m_stable.png
├── telemetry_raw_0019_50m.csv
├── telemetry_projected_0019_50m.csv
├── projection_errors_0019_50m.csv
├── captured_drone_path_0019_50m.kml
├── projected_center_path_0019_50m.kml
├── projection_paths_0019_50m.png
├── projection_offset_0019_50m.png
├── projection_error_0019_50m.png
└── metrics_summary.csv
```

---

## Results on the provided SRT files

The experiment was run at `1 Hz`, with camera angle `45 degrees`.

| Video | Raw SRT records | Samples used | Altitude range | MAE between projected center and drone path | RMSE |
|---|---:|---:|---:|---:|---:|
| `0017` stable 120 m | 7546 | 231 | 110.4-120.4 m | 119.78 m | 119.78 m |
| `0019` 50 m | 3535 | 118 sampled / 114 valid bearings | 49.7-49.9 m | 49.79 m | 49.79 m |

Interpretation:

At 45 degrees, the projected video-center point should be roughly one altitude ahead of the drone. Therefore, about 50 m offset for the 50 m flight and about 120 m offset for the 120 m flight is expected.

---

## Run the full visual navigation pipeline

This requires the MP4 files locally.

```bash
bash scripts/run_air3_full_pipeline.sh
```

The pipeline uses:

- Reference / preprocessing flight: `DJI_20260427152226_0017_D` — approximately 120m altitude
- Test / navigation flight: `DJI_20260427152735_0019_D` — approximately 50m altitude

The run produced:
- Preprocessing outputs written to: outputs/reference_0017_120m
- Navigation outputs written to: outputs/navigation_0019_50m

The evaluation results were:

{
  "count": 114,
  "mae_m": 122.99,
  "rmse_m": 187.52,
  "median_m": 72.73,
  "cep50_m": 72.73,
  "p95_m": 489.22,
  "max_m": 737.88
}

Interpretation:

The full pipeline demonstrates the GNSS-denied visual navigation stage.
The 120m flight is used as the preprocessed visual reference, and the 50m flight is used as the test flight.

The median error is approximately 72.7m, which means that half of the evaluated points were within about 
73 meters from the SRT-based reference path.

The RMSE and p95 errors are larger because the raw visual matching contains outliers. These outliers are 
expected in this dataset because the reference and test videos were captured at different altitudes, around 
120m and 50m, which introduces scale changes and viewpoint differences.

Therefore, the full pipeline is useful as a working proof-of-concept for visual navigation, while the results also 
show the need for confidence filtering, better keyframe selection, and stronger feature matching in future improvements.

The full pipeline does:

1. Preprocess `0017` as the reference flight.
2. Extract keyframes and ORB descriptors.
3. Use `0019` as the query flight.
4. Match query frames to the reference database.
5. Estimate video-center coordinates without using query GNSS.
6. Evaluate with query SRT only after the fact.

Manual commands:

```bash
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
  --camera-angle-deg 45
```

---

## Literature review and platform selection

The literature review is in:

```text
docs/literature_review.md
```

The important point is that the review focuses on runnable methods and platforms, not only theoretical papers.

The selected research-grade direction is:

- HLoc / Hierarchical Localization.
- SuperPoint/SuperGlue or LightGlue as modern feature matching backends.

The implemented baseline uses OpenCV ORB because it is easy to install and run during a class presentation. The code is structured so the feature backend can later be replaced by HLoc/LightGlue.

---

## Algorithm design

Detailed algorithm design is in:

```text
docs/algorithm_design.md
```

It covers:

- preprocessing stage
- navigation stage
- SRT-only preliminary experiment
- projection model
- missing yaw/gimbal-yaw limitation
- evaluation outputs

---

## Presentation preparation

Use:

```text
docs/presentation_notes.md
```

It contains a short explanation for the class presentation: dataset choice, method, assumption, platform selection, and experiment results.

---

## GitHub submission checklist

Before submitting:

```bash
python -m visual_nav.cli run-air3-srt --out-dir outputs/final_results
```

Check that these files exist:

- `README.md`
- `docs/literature_review.md`
- `docs/algorithm_design.md`
- `docs/presentation_notes.md`
- `scripts/run_srt_only_experiments.sh`
- `outputs/final_results/metrics_summary.csv`
- KML files and PNG plots in `outputs/final_results/`

Then create the GitHub repository:

```bash
git init
git add README.md requirements.txt pyproject.toml data docs scripts src outputs/final_results
git commit -m "Add DJI Air 3 optical navigation assignment solution"
gh repo create visual-drone-navigation-ex1 --public --source=. --remote=origin --push
```

If Git refuses to add outputs because of `.gitignore`, use:

```bash
git add -f outputs/final_results
```
