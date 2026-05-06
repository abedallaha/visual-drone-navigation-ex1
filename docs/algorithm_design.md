# Algorithm Design

## Problem definition

Input during preprocessing:

- Reference drone video.
- SRT telemetry containing time, frame count, GNSS latitude/longitude, altitude, focal length, and camera metadata.
- Camera angle: 45 degrees for the selected DJI Air 3 data.

Input during navigation:

- New video stream.
- Telemetry without GNSS.
- The preprocessing database created from the reference flight.

Output:

- The geographic coordinate of the point on the ground viewed at the center of the video frame.

## Important data limitation

The DJI Air 3 SRT files provide frame timing, GNSS, relative altitude, absolute altitude and camera metadata. They do **not** include drone yaw/gimbal yaw. Therefore, for the preliminary SRT-only experiment the horizontal looking direction is estimated using course-over-ground from consecutive GNSS fixes.

This is an explicit engineering assumption:

> camera_forward_direction ≈ course_over_ground

It is used only to produce a reproducible preliminary experiment from the available data. It is documented as a limitation because if the gimbal yaw differs from the drone movement direction, projection error will increase.

## Coordinate and projection model

For a frame at relative altitude `h` and camera angle `theta`, the ground offset from the drone nadir point is:

```text
horizontal_offset = h * tan(theta)
```

The assignment data uses `theta = 45 degrees`, therefore:

```text
horizontal_offset ≈ h
```

For the 50 m video, the projected center is approximately 50 m ahead of the drone.
For the 120 m video, the projected center is approximately 120 m ahead of the drone.

Given a drone coordinate `(lat, lon)`, an estimated course angle `bearing`, and the offset distance, the projected center point is computed using a spherical Earth destination-point formula.

## Preprocessing algorithm

### Inputs

- `reference_video.mp4`
- `reference_telemetry.srt`
- `camera_angle_deg = 45`
- optional altitude filter, e.g. `rel_alt >= 110` for the stable 120 m part of video `0017`.

### Steps

1. Parse SRT into a telemetry table:
   - frame number
   - video timestamp
   - wall-clock timestamp
   - latitude
   - longitude
   - relative altitude
   - absolute altitude
   - focal length and camera metadata

2. Downsample telemetry to keyframe rate, default `1 Hz`.

3. Filter invalid/undesired records:
   - For `0017`, keep only `rel_alt >= 110 m` so the 120 m experiment is not polluted by takeoff frames.
   - Keep records with valid latitude/longitude.

4. Estimate horizontal direction:
   - Compute bearing between consecutive GNSS samples.
   - If the drone barely moves, reuse the last valid bearing.

5. Project video center to ground:
   - Compute `ground_offset_m = rel_alt_m * tan(45 deg)`.
   - Move from drone GNSS coordinate along the estimated bearing.

6. Extract visual keyframes from the reference video at the same sample rate.

7. Compute local visual descriptors for each keyframe:
   - Default implementation: OpenCV ORB.
   - Research upgrade: HLoc with SuperPoint/LightGlue.

8. Save preprocessing database:
   - `keyframes.csv`
   - `features_orb.npz`
   - `frames/*.jpg`
   - metadata JSON.

### Preprocessing output schema

For each keyframe we save:

- `video_time_s`
- `frame_index`
- `latitude`, `longitude` from reference GNSS
- `rel_alt_m`
- `course_deg`
- `ground_offset_m`
- `center_latitude`, `center_longitude`
- image filename
- number of keypoints
- feature extraction status

## Navigation algorithm without GNSS

### Inputs

- Query video stream.
- Optional telemetry without GNSS, e.g. altitude and camera angle.
- Preprocessed reference database.

### Steps

1. Read one frame from the query stream at real-time rate.
2. Extract local visual features from the frame.
3. Compare query descriptors with all or top-K reference keyframes.
4. Choose the best reference frame using match score and minimum match count.
5. If the match is reliable:
   - Return the stored projected ground coordinate of the matched reference keyframe.
6. If the match is not reliable:
   - Mark frame as `no_reliable_match`.
   - For a continuous presentation path, interpolate between nearby valid anchors.
7. Save estimated path and per-frame confidence values.

### Why this is valid for GNSS-denied navigation

The query GNSS is not used by the matching algorithm. The system uses only image similarity to localize the query frame against the preprocessed reference database. Query SRT can optionally be supplied only for measuring error after the fact.

## Preliminary experiment required by the lecturer

The preliminary experiment is SRT-only and fully reproducible without MP4 files.

For each selected DJI Air 3 SRT:

1. Parse telemetry.
2. Downsample to `1 Hz`.
3. Compute course-over-ground.
4. Project the video-center ground path using the 45-degree camera angle.
5. Compare projected video-center path with the captured drone GNSS path from SRT.
6. Export:
   - CSV files
   - KML files
   - path plots
   - offset plot
   - error plot
   - `metrics_summary.csv`

## Experimental results from the provided SRT files

The experiment was run with:

```bash
python -m visual_nav.cli run-air3-srt \
  --srt-120m data/raw/DJI_20260427152226_0017_D.SRT \
  --srt-50m data/raw/DJI_20260427152735_0019_D.SRT \
  --out-dir outputs/final_results \
  --sample-hz 1 \
  --camera-angle-deg 45 \
  --min-alt-120m 110
```

Summary:

| Video | Samples used | Altitude range | MAE projected-center vs drone path | RMSE | Interpretation |
|---|---:|---:|---:|---:|---|
| `0017` stable 120 m | 231 | 110.4-120.4 m | 119.78 m | 119.78 m | Expected: camera looks about one altitude ahead |
| `0019` 50 m | 118 sampled / 114 valid bearings | 49.7-49.9 m | 49.79 m | 49.79 m | Expected: camera looks about one altitude ahead |

The errors are not a failure. They represent the geometric distance between the drone location and the ground point at the center of the video.

## Implemented full visual navigation pipeline

In addition to the SRT-only preliminary experiment, the project also implements a complete two-stage visual navigation pipeline on the selected DJI Air 3 data.

The full pipeline was executed with:

```bash
bash scripts/run_air3_full_pipeline.sh
```

The run produced:

```text
Preprocessing outputs written to: outputs/reference_0017_120m
Navigation outputs written to: outputs/navigation_0019_50m
```

### Reference flight used for preprocessing

The reference flight is:

```text
DJI_20260427152226_0017_D
```

This is the approximately 120 m DJI Air 3 flight.
During preprocessing, the system parses the SRT telemetry, filters the stable-altitude section, computes projected video-center ground points, extracts visual reference information, and saves the preprocessing artifacts to:

```text
outputs/reference_0017_120m
```

This directory represents the prepared reference database used later by the navigation stage.

### Test flight used for GNSS-denied navigation

The test flight is:

```text
DJI_20260427152735_0019_D
```

This is the approximately 50 m DJI Air 3 flight.
During the navigation stage, the query GNSS is not used by the localization logic. The system estimates the path using the reference information created during preprocessing.

The SRT GNSS of the test flight is used only after navigation, for evaluation.

The navigation outputs were written to:

```text
outputs/navigation_0019_50m
```

### Full pipeline evaluation results

The full pipeline produced the following metrics:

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

### Interpretation

The full pipeline demonstrates the complete GNSS-denied workflow required by the assignment:

1. Preprocess a reference flight with GNSS.
2. Build a reusable reference database.
3. Run navigation on a later flight while treating GNSS as unavailable.
4. Use GNSS only for final error evaluation.

The median error is approximately `72.73 m`, which means that half of the evaluated navigation estimates were within about 73 meters of the SRT-based reference path.

The MAE and RMSE are higher because the raw visual matching contains outliers. This is expected in the selected dataset because the two flights were recorded at significantly different altitudes:

- Reference flight: approximately `120 m`
- Test flight: approximately `50 m`

This altitude difference causes scale changes, different visible ground areas, and viewpoint changes between the reference frames and query frames.

Therefore, the implemented full pipeline should be interpreted as a working proof-of-concept for the complete algorithm. A production-grade system would improve the result by adding stronger confidence filtering, better keyframe selection, and more robust feature matching such as SuperPoint, LightGlue, or HLoc.

## Limitations and future improvements

1. **Missing yaw/gimbal yaw in SRT:** course-over-ground is an approximation.
2. **Flat-ground approximation:** using relative altitude assumes the terrain under the drone is close to takeoff elevation.
3. **ORB is a baseline:** LightGlue/HLoc would be stronger for viewpoint and altitude changes.
4. **No absolute visual map:** if we add ODM/COLMAP, we can project pixels to a georeferenced 3D/orthomosaic map.
5. **Real-time performance:** current baseline samples at 1 Hz. Faster rates can be achieved using image retrieval, top-K matching, GPU feature extractors, and frame tracking.
6. **Visual matching outliers:** the full pipeline contains large outliers because the reference and test flights were captured at different altitudes, approximately 120 m and 50 m. This creates scale and viewpoint changes. Confidence filtering and stronger feature matching would reduce these outliers.
