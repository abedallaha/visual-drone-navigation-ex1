# Presentation Notes

This project solves an optical navigation problem for a drone in a GNSS-denied scenario. During preprocessing, we use a reference flight that includes video and SRT telemetry with GNSS. During navigation, a new video stream is localized visually against the preprocessed reference data, and the output is the geographic coordinate of the video center point on the ground.

## Dataset choice

I chose the DJI Air 3 option because it contains original video files and SRT telemetry. It also contains two useful flight heights:

- `0017`: 120 m at 45 degrees. I use the stable part only, after `rel_alt >= 110 m`.
- `0019`: 50 m at 45 degrees.

This makes the experiment clean because both videos are from the same drone and camera angle, but with different heights.

## Main challenge

The SRT files include GNSS and altitude, but not drone yaw or gimbal yaw. To avoid hiding assumptions, I explicitly estimate the forward camera direction from course-over-ground. This is a limitation, but it is a valid engineering baseline for the preliminary experiment.

## Algorithm explanation

### Preprocessing

1. Read SRT telemetry.
2. Downsample to 1 Hz.
3. Compute bearing between consecutive GNSS samples.
4. Project the camera center to the ground using altitude and 45-degree angle.
5. Extract keyframes from the reference video.
6. Save visual descriptors and projected ground coordinates.

### Navigation

1. Receive a query video frame without GNSS.
2. Extract visual descriptors.
3. Match the query frame to reference keyframes.
4. Use the matched reference keyframe to estimate the video-center coordinate.
5. Use query SRT only after the run for evaluation.

## Platform selection

I reviewed runnable tools, not only theoretical papers. The strongest research direction is HLoc with SuperPoint/LightGlue, because it follows the standard visual localization pipeline: image retrieval, feature matching, and geometric verification. For an easy-to-build submission, I implemented an OpenCV ORB baseline that can run without downloading neural-network weights.

## Preliminary experiment results

With 45-degree camera angle, the horizontal offset is approximately equal to the altitude:

- 50 m video: projected center is about 49.8 m from the drone path.
- 120 m video: projected center is about 119.8 m from the drone path.

This confirms that the geometry behaves as expected.

## Full pipeline demo result

The complete pipeline was also executed on the selected DJI Air 3 data:

```bash
bash scripts/run_air3_full_pipeline.sh
```

This command runs the complete two-stage workflow:

### 1. Preprocessing stage

- Reference flight: `DJI_20260427152226_0017_D`
- Approximate altitude: 120 m
- Output directory: `outputs/reference_0017_120m`

In this stage, the reference flight is processed once. The system parses its SRT telemetry, extracts reference information, computes projected video-center ground coordinates, and prepares the data used later by the navigation stage.

### 2. GNSS-denied navigation stage

- Test flight: `DJI_20260427152735_0019_D`
- Approximate altitude: 50 m
- Output directory: `outputs/navigation_0019_50m`

In this stage, the test-flight GNSS is treated as unavailable for navigation. The algorithm estimates the path using the preprocessed reference data. The SRT GNSS of the test flight is used only afterward for error evaluation.

The full pipeline produced the following evaluation metrics:

```json
{
  "count": 114,
  "mae_m": 122.99,
  "rmse_m": 187.52,
  "median_m": 72.73,
  "cep50_m": 72.73,
  "p95_m": 489.22,
  "max_m": 737.88
}
```

### What to say in class about this result

The full pipeline demonstrates the complete idea of the assignment:

- First, I preprocess a reference flight that contains GNSS.
- Then, I run a second flight as a GNSS-denied navigation scenario.
- During navigation, the algorithm does not use the test-flight GNSS.
- The test-flight GNSS is used only afterward to evaluate the error.

The median error is about `72.7 m`, which means that half of the estimated points are within about 73 meters from the SRT-based reference path.

The larger RMSE, p95, and maximum error values are caused by visual-matching outliers. This is expected because the reference flight was captured at about 120 m while the test flight was captured at about 50 m. This creates scale changes, different visible ground regions, and viewpoint differences.

This shows that the pipeline is runnable and complete, but also that a stronger feature matcher such as LightGlue or HLoc would improve robustness.

## Possible questions from the lecturer

### Why are the full-pipeline errors larger than the SRT-only experiment?

Because these are two different experiments.

The SRT-only experiment is a geometric projection test. It uses telemetry and camera angle to compute where the center of the video should fall on the ground.

The full pipeline is harder. It tries to localize the 50 m test flight using a visual reference built from the 120 m flight. The altitude difference creates scale and viewpoint changes, so some visual matches become outliers.

### Why did you choose DJI Air 3?

I chose it because it provides original video files and SRT telemetry, and it includes two flights with the same camera angle but different altitudes. This makes it suitable for demonstrating both geometric projection and the effect of altitude difference on visual matching.

### Why did you use ORB instead of only HLoc or LightGlue?

The lecturer asked for runnable tools. ORB is lightweight, easy to install, and easy to explain in class. HLoc and LightGlue are stronger research-grade directions, and I document them as the recommended upgrade path. The baseline is intentionally simple and reproducible.

### Is GNSS used during navigation?

No. In the navigation stage, query GNSS is treated as unavailable. GNSS from the query SRT is used only after the run to evaluate the estimated path.

### What is the main limitation?

The main limitations are missing yaw/gimbal yaw in the SRT and visual-matching outliers caused by the altitude difference between the 120 m reference flight and the 50 m test flight.

## What to emphasize if asked

- GNSS is used for preprocessing and evaluation only.
- Query GNSS is not used in the visual navigation algorithm.
- Missing yaw/gimbal yaw is documented clearly.
- The code is easy to build and the research platform extension is realistic.
- Outputs include CSV, KML, plots, and metrics.
- The full pipeline was actually executed on the selected DJI Air 3 data.
- The raw visual results include outliers, and this is explained by the altitude/viewpoint difference.
