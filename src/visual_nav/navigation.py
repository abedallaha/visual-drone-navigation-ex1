"""GNSS-denied visual navigation baseline.

Given a preprocessed reference map and a query video, estimate the ground
coordinate of the video center using image matching.  GNSS from the query SRT is
never used by the matching algorithm; it is optional and used only for evaluation.
"""

from __future__ import annotations

from pathlib import Path
import json
from typing import Optional

import numpy as np
import pandas as pd

from .export import ensure_dir
from .projection import add_course_and_projection
from .srt_parser import parse_srt, sample_by_time


def _require_cv2():
    try:
        import cv2  # type: ignore
        return cv2
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("OpenCV is required. Install with: pip install opencv-python") from exc


def _load_orb_features(reference_dir: str | Path) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    reference_dir = Path(reference_dir)
    keyframes = pd.read_csv(reference_dir / "keyframes.csv")
    archive = np.load(reference_dir / "features_orb.npz", allow_pickle=False)
    desc = {}
    for key in archive.files:
        if key.startswith("desc::"):
            desc[key.replace("desc::", "", 1)] = archive[key]
    return keyframes, desc


def _match_score(cv2, query_desc: np.ndarray, ref_desc: np.ndarray) -> tuple[int, float]:
    if query_desc is None or ref_desc is None or len(query_desc) == 0 or len(ref_desc) == 0:
        return 0, 0.0
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    matches = matcher.knnMatch(query_desc, ref_desc, k=2)
    good = []
    for pair in matches:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < 0.75 * n.distance:
            good.append(m)
    if not good:
        return 0, 0.0
    avg_dist = float(np.mean([m.distance for m in good]))
    score = len(good) / (1.0 + avg_dist)
    return len(good), score


def navigate_video(
    reference_dir: str | Path,
    query_video_path: str | Path,
    output_dir: str | Path,
    query_srt_path: str | Path | None = None,
    sample_hz: float = 1.0,
    camera_angle_deg: float = 45.0,
    min_matches: int = 14,
    min_score: float = 0.15,
    max_frames: int | None = None,
    resize_width: int = 960,
) -> Path:
    """Estimate query video-center coordinates by matching query frames to reference keyframes."""
    cv2 = _require_cv2()
    out = ensure_dir(output_dir)
    ref_df, ref_desc = _load_orb_features(reference_dir)
    ref_by_image = {str(Path(p).name): row for _, row in ref_df.iterrows() for p in [row["keyframe_image"]]}

    cap = cv2.VideoCapture(str(query_video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open query video: {query_video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration_s = total_frames / fps if total_frames > 0 else 0.0

    if query_srt_path:
        qtel = parse_srt(query_srt_path)
        qtel = sample_by_time(qtel, sample_hz=sample_hz)
        qtel = add_course_and_projection(qtel, camera_angle_deg=camera_angle_deg)
        query_times = qtel["video_time_s"].tolist()
    else:
        step = 1.0 / sample_hz
        query_times = list(np.arange(0.0, duration_s, step))
        qtel = None

    orb = cv2.ORB_create(nfeatures=2500, scaleFactor=1.2, nlevels=8, edgeThreshold=15)
    rows = []
    for idx, t in enumerate(query_times):
        if max_frames is not None and idx >= max_frames:
            break
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * fps)))
        ok, frame = cap.read()
        if not ok:
            continue
        if resize_width and frame.shape[1] > resize_width:
            frame = cv2.resize(frame, (resize_width, int(frame.shape[0] * (resize_width / frame.shape[1]))))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        kps, desc = orb.detectAndCompute(gray, None)
        best = {"image": None, "matches": 0, "score": 0.0, "status": "no_match"}
        for image_name, rd in ref_desc.items():
            n_matches, score = _match_score(cv2, desc, rd)
            if score > best["score"]:
                best = {"image": image_name, "matches": n_matches, "score": score, "status": "candidate"}
        status = "ok" if best["matches"] >= min_matches and best["score"] >= min_score else "no_reliable_match"
        est_lat = np.nan
        est_lon = np.nan
        ref_time_s = np.nan
        if status == "ok" and best["image"] in ref_by_image:
            ref_row = ref_by_image[best["image"]]
            est_lat = float(ref_row["center_latitude"])
            est_lon = float(ref_row["center_longitude"])
            ref_time_s = float(ref_row["video_time_s"])

        row = {
            "query_index": idx,
            "query_video_time_s": float(t),
            "estimated_center_latitude": est_lat,
            "estimated_center_longitude": est_lon,
            "matched_reference_image": best["image"],
            "matched_reference_time_s": ref_time_s,
            "num_query_keypoints": 0 if kps is None else int(len(kps)),
            "num_good_matches": int(best["matches"]),
            "match_score": float(best["score"]),
            "status": status,
        }
        if qtel is not None:
            nearest_idx = (qtel["video_time_s"] - t).abs().idxmin()
            truth = qtel.loc[nearest_idx]
            row.update({
                "truth_drone_latitude": truth["latitude"],
                "truth_drone_longitude": truth["longitude"],
                "truth_center_latitude": truth["center_latitude"],
                "truth_center_longitude": truth["center_longitude"],
                "truth_rel_alt_m": truth["rel_alt_m"],
            })
        rows.append(row)

    cap.release()
    result = pd.DataFrame(rows)

    # Interpolate missing estimates for presentation and continuity, while
    # retaining the original status column for honest evaluation.
    if not result.empty:
        result["estimated_center_latitude_interpolated"] = result["estimated_center_latitude"].interpolate(limit_direction="both")
        result["estimated_center_longitude_interpolated"] = result["estimated_center_longitude"].interpolate(limit_direction="both")
    result.to_csv(out / "estimated_path.csv", index=False)
    (out / "navigation_metadata.json").write_text(json.dumps({
        "reference_dir": str(reference_dir),
        "query_video_path": str(query_video_path),
        "query_srt_path": str(query_srt_path) if query_srt_path else None,
        "sample_hz": sample_hz,
        "camera_angle_deg": camera_angle_deg,
        "min_matches": min_matches,
        "min_score": min_score,
        "important_note": "Query GNSS is not used for matching; it is used only for evaluation if query_srt_path is supplied.",
    }, indent=2), encoding="utf-8")
    return out
