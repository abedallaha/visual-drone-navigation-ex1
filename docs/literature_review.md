# Literature Review — Runnable Visual Navigation Tools for Low-Flying Drones

## Selection rule

The lecturer's main requirement was practical: the literature review should focus on methods that can be executed or adapted. Therefore, this review gives priority to papers/tools with public code, documentation, and a realistic path to running on our DJI Air 3 videos.

The assignment range is low-flying drones, about 20-200 m. Our selected data is DJI Air 3 at 120 m and 50 m, both with 45-degree camera angle and SRT telemetry.

## Candidate platforms and runnable methods

| Method / platform | Main idea | Open-source status | Can it run for this project? | Strengths | Limitations for our data | Decision |
|---|---|---:|---:|---|---|---|
| HLoc — Hierarchical Localization | Image retrieval + local feature matching + geometric pose estimation | Public GitHub | Yes, but heavier setup | Strong visual localization design; supports modern feature/matching backends; good research baseline | Requires careful setup, image database, and sometimes a 3D SfM model | Main reference platform for the full algorithm design |
| SuperPoint/SuperGlue / LightGlue | Learned local features and robust matching between images | Public GitHub | Yes | Stronger than simple ORB/SIFT under viewpoint change; LightGlue is designed for fast matching | More dependencies and model weights; may need GPU for real-time speed | Recommended upgrade path; documented as future backend |
| COLMAP | Structure-from-Motion and Multi-View Stereo | Public GitHub | Yes | Can build sparse/dense 3D map from overlapping frames | Heavy for a class demo; requires enough visual overlap and calibration | Useful for high-quality reference map, not used as default code path |
| OpenDroneMap / ODM | Drone photogrammetry: orthomosaic, 3D model, DEM | Public GitHub | Yes | Excellent for creating georeferenced aerial maps from drone images | Large dependency footprint; best for mapping batches, less for real-time matching | Useful if we want an orthomosaic/reference map |
| OpenDroneMap CameraLib | Forward/backward projection between camera pixels and geographic coordinates on ODM datasets | Public GitHub | Yes, if an ODM project exists | Directly relevant to “pixel to geographic coordinate” | Needs an ODM reconstructed/georeferenced dataset first | Important reference for future georeferenced projection |
| UAV visual localization benchmarks/datasets | Drone image localization using retrieval, matching, and PnP | Public code/data in several projects | Partially | Shows accepted research structure for UAV localization | Often uses satellite/aerial map references rather than our exact DJI video pair | Used for method justification |
| This project’s default implementation | SRT parser + geometric projection + OpenCV ORB matching baseline | Implemented here | Yes | Very easy to build and run; no heavy model download; works with available SRT and local MP4 | Less robust than HLoc/LightGlue; ORB may fail across altitude/viewpoint changes | Used as the reproducible submission baseline |

## Selected practical approach

The project uses a two-layer approach:

1. **Runnable baseline included in the repository:**
   OpenCV ORB feature extraction/matching, SRT-based telemetry parsing, line-of-sight ground projection, CSV/KML/plot outputs, and evaluation.

2. **Research-grade platform recommended for extension:**
   HLoc with SuperPoint/LightGlue-style matching. This is the most suitable platform direction because the standard visual localization pipeline is exactly what the assignment asks for: preprocessing creates a reference image database/map, and navigation localizes a query image without using GNSS.

This decision is intentional. The repository must be easy to build for presentation, so the default command should run with normal Python packages. At the same time, the documented algorithm is compatible with stronger platforms.

## Practical platform decision after running the DJI Air 3 pipeline

After reviewing runnable visual-navigation and visual-localization platforms, the implemented project uses a practical baseline pipeline based on:

- SRT telemetry parsing.
- Geometric ground projection.
- OpenCV-based visual feature extraction and matching.
- Reference-flight preprocessing.
- GNSS-denied test-flight localization.
- SRT-based evaluation only after navigation.

The reason for using this baseline is that it is lightweight, easy to build, easy to explain in class, and can run directly on the selected DJI Air 3 data without requiring heavy 3D reconstruction or a GPU-based deep-learning setup.

The full pipeline was tested on the selected dataset:

- Reference flight: `DJI_20260427152226_0017_D`, approximately 120 m altitude.
- Test flight: `DJI_20260427152735_0019_D`, approximately 50 m altitude.

This confirms that the selected implementation direction is runnable and reproducible, which matches the lecturer's requirement that the literature review should focus on methods and platforms that can actually be executed.

### Why this platform was selected

The reviewed platforms can be divided into three practical groups:

| Platform type | Examples | Advantages | Limitations | Decision |
|---|---|---|---|---|
| Classical local features | OpenCV ORB/SIFT-style matching | Lightweight, easy to run, simple to explain, suitable for a course-project baseline | Less robust to large scale and viewpoint changes | Used as the implemented baseline |
| Modern learned matching | SuperPoint, SuperGlue, LightGlue, HLoc | More robust visual localization and matching; better for difficult viewpoint changes | Heavier setup, model weights, and possibly GPU requirements | Recommended upgrade path |
| 3D/photogrammetry platforms | COLMAP, OpenDroneMap | Can build strong 3D or orthomosaic reference maps | Heavy preprocessing and more complex workflow | Future improvement, not required for the baseline |

### Connection to our implementation

The implemented system follows the practical conclusion of the literature review:

1. Start with a runnable and explainable baseline.
2. Use the reference flight to build a reusable visual/telemetry database.
3. Run the test flight as a GNSS-denied navigation scenario.
4. Evaluate the estimated path against SRT GNSS only after the navigation stage.
5. Document the observed limitations and propose stronger open-source upgrades such as LightGlue or HLoc.

The full pipeline results show that the baseline is functional but still affected by visual-matching outliers, mainly because the reference and test flights were captured at different altitudes, approximately 120 m and 50 m. This supports the literature-review conclusion that stronger feature matching or hierarchical localization would improve robustness in future versions.

## Relation to the DJI Air 3 experiment

Our selected videos include SRT telemetry but the SRT files do not expose drone yaw or gimbal yaw. Therefore, the preliminary geometric experiment computes course-over-ground from consecutive SRT GNSS samples. The visual navigation stage is designed so query GNSS is not used for localization; it is only used later for evaluation.

The practical implementation therefore separates the roles of GNSS clearly:

- **Preprocessing/evaluation:** GNSS from SRT is available and used to build/evaluate the reference data.
- **Navigation:** query GNSS is treated as unavailable; localization is based on visual matching against the preprocessed reference database.
- **Projection:** when yaw/gimbal yaw is missing, course-over-ground is used as a documented approximation.

## References to repositories / tools

- HLoc / Hierarchical Localization: https://github.com/cvg/Hierarchical-Localization
- LightGlue: https://github.com/cvg/LightGlue
- COLMAP: https://github.com/colmap/colmap
- OpenDroneMap / ODM: https://github.com/OpenDroneMap/ODM
- OpenDroneMap CameraLib: https://github.com/OpenDroneMap/CameraLib
- UAV-AVL Benchmark: https://github.com/UAV-AVL/Benchmark
- DenseUAV: https://github.com/Dmmm1997/DenseUAV
- UAV-VisLoc: https://github.com/IntelliSensing/UAV-VisLoc
