"""Video preprocessing stage for the visual navigation pipeline.

The assignment requires a complete preprocessing and navigation design.  This
module implements a practical, easy-to-build baseline using OpenCV ORB features.
It also provides the clean data interface needed to replace ORB with HLoc,
SuperPoint/LightGlue, or another open-source platform later.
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
    except Exception as exc:  # pragma: no cover - depends on local installation
        raise RuntimeError(
            "OpenCV is required for video preprocessing. Install with: pip install opencv-python"
        ) from exc


def telemetry_at_time(telemetry: pd.DataFrame, time_s: float) -> dict:
    """Return nearest telemetry record to a video timestamp."""
    idx = (telemetry["video_time_s"] - time_s).abs().idxmin()
    return telemetry.loc[idx].to_dict()


def extract_keyframes_and_features(
    video_path: str | Path,
    srt_path: str | Path,
    output_dir: str | Path,
    sample_hz: float = 1.0,
    camera_angle_deg: float = 45.0,
    min_alt_m: float | None = None,
    max_frames: int | None = None,
    resize_width: int = 960,
) -> Path:
    """Build a visual reference map from a video + SRT telemetry pair.

    Outputs
    -------
    keyframes.csv:
        Metadata, captured GNSS, and projected video-center coordinates.
    features_orb.npz:
        ORB descriptors and keypoints for every selected frame.
    frames/*.jpg:
        Extracted keyframes.
    """
    cv2 = _require_cv2()
    out = ensure_dir(output_dir)
    frames_dir = ensure_dir(out / "frames")

    tel = parse_srt(srt_path)
    tel = sample_by_time(tel, sample_hz=sample_hz)
    if min_alt_m is not None:
        tel = tel[tel["rel_alt_m"] >= float(min_alt_m)].reset_index(drop=True)
    tel = add_course_and_projection(tel, camera_angle_deg=camera_angle_deg)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)

    orb = cv2.ORB_create(nfeatures=2500, scaleFactor=1.2, nlevels=8, edgeThreshold=15)
    rows: list[dict] = []
    descriptors: dict[str, np.ndarray] = {}
    keypoints: dict[str, np.ndarray] = {}

    for count, row in enumerate(tel.itertuples(index=False)):
        if max_frames is not None and count >= max_frames:
            break
        frame_number = int(round(float(row.video_time_s) * fps))
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ok, frame = cap.read()
        if not ok:
            continue
        scale = 1.0
        if resize_width and frame.shape[1] > resize_width:
            scale = resize_width / frame.shape[1]
            frame = cv2.resize(frame, (resize_width, int(frame.shape[0] * scale)))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        kps, desc = orb.detectAndCompute(gray, None)
        if desc is None or len(kps) < 20:
            status = "too_few_features"
            desc = np.zeros((0, 32), dtype=np.uint8)
        else:
            status = "ok"
        name = f"frame_{int(row.frame_index):06d}_{float(row.video_time_s):08.2f}.jpg"
        cv2.imwrite(str(frames_dir / name), frame)
        kp_array = np.array([[kp.pt[0], kp.pt[1], kp.size, kp.angle, kp.response, kp.octave] for kp in kps], dtype=np.float32)
        descriptors[name] = desc
        keypoints[name] = kp_array
        record = row._asdict()
        record.update({
            "keyframe_image": str(Path("frames") / name),
            "feature_status": status,
            "num_keypoints": int(len(kps)),
            "resize_scale": scale,
            "video_fps": fps,
        })
        rows.append(record)

    cap.release()
    key_df = pd.DataFrame(rows)
    key_df.to_csv(out / "keyframes.csv", index=False)
    np.savez_compressed(out / "features_orb.npz", **{f"desc::{k}": v for k, v in descriptors.items()}, **{f"kp::{k}": v for k, v in keypoints.items()})
    metadata = {
        "video_path": str(video_path),
        "srt_path": str(srt_path),
        "sample_hz": sample_hz,
        "camera_angle_deg": camera_angle_deg,
        "min_alt_m": min_alt_m,
        "feature_type": "OpenCV ORB baseline",
        "note": "This is an easy-to-run baseline; HLoc/LightGlue can replace the feature backend.",
    }
    (out / "preprocess_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return out
