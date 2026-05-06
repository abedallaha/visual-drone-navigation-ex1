"""Command line interface for the visual drone navigation assignment."""

from __future__ import annotations

from pathlib import Path
import argparse
import json
import sys

import pandas as pd

from .evaluation import projection_vs_drone_metrics, summarize_errors, point_errors_m
from .export import ensure_dir, write_kml_line, write_points_kml
from .navigation import navigate_video
from .plotting import plot_error, plot_offset, plot_paths
from .preprocessing import extract_keyframes_and_features
from .projection import add_course_and_projection
from .srt_parser import parse_srt, sample_by_time


def cmd_srt_to_csv(args: argparse.Namespace) -> int:
    out = Path(args.out)
    ensure_dir(out.parent)
    df = parse_srt(args.srt)
    df.to_csv(out, index=False)
    print(f"Parsed {len(df)} telemetry records -> {out}")
    return 0


def _run_single_srt_experiment(
    srt_path: str | Path,
    out_dir: str | Path,
    label: str,
    sample_hz: float,
    camera_angle_deg: float,
    min_alt_m: float | None,
) -> dict:
    out = ensure_dir(out_dir)
    tel = parse_srt(srt_path)
    tel_raw = tel.copy()
    tel = sample_by_time(tel, sample_hz=sample_hz)
    if min_alt_m is not None:
        tel = tel[tel["rel_alt_m"] >= float(min_alt_m)].reset_index(drop=True)
    tel = add_course_and_projection(tel, camera_angle_deg=camera_angle_deg)
    tel.to_csv(out / f"telemetry_projected_{label}.csv", index=False)
    tel_raw.to_csv(out / f"telemetry_raw_{label}.csv", index=False)

    metrics_df, metrics = projection_vs_drone_metrics(tel)
    metrics_df.to_csv(out / f"projection_errors_{label}.csv", index=False)

    write_kml_line(metrics_df, "latitude", "longitude", out / f"captured_drone_path_{label}.kml", f"Captured drone path {label}", altitude_col="rel_alt_m")
    write_kml_line(metrics_df, "center_latitude", "center_longitude", out / f"projected_center_path_{label}.kml", f"Projected video center path {label}")
    write_points_kml(metrics_df, "center_latitude", "center_longitude", out / f"projected_center_points_{label}.kml", f"Projected center points {label}", every=1)
    plot_paths(metrics_df, out / f"projection_paths_{label}.png", f"DJI Air 3 {label}: captured path vs video-center projection")
    plot_offset(metrics_df, out / f"projection_offset_{label}.png", f"DJI Air 3 {label}: offset and altitude")
    plot_error(metrics_df, out / f"projection_error_{label}.png", f"DJI Air 3 {label}: projected center vs drone path")

    result = metrics.as_dict()
    result.update({
        "label": label,
        "srt": Path(srt_path).name,
        "sample_hz": sample_hz,
        "camera_angle_deg": camera_angle_deg,
        "min_alt_m": min_alt_m,
        "raw_records": len(tel_raw),
        "sampled_records": len(tel),
        "min_rel_alt_m": float(tel["rel_alt_m"].min()) if not tel.empty else None,
        "max_rel_alt_m": float(tel["rel_alt_m"].max()) if not tel.empty else None,
    })
    return result


def cmd_project(args: argparse.Namespace) -> int:
    result = _run_single_srt_experiment(args.srt, args.out_dir, args.label, args.sample_hz, args.camera_angle_deg, args.min_alt_m)
    print(json.dumps(result, indent=2))
    return 0


def cmd_run_air3_srt(args: argparse.Namespace) -> int:
    out = ensure_dir(args.out_dir)
    res = []
    res.append(_run_single_srt_experiment(args.srt_120m, out, "0017_120m_stable", args.sample_hz, args.camera_angle_deg, args.min_alt_120m))
    res.append(_run_single_srt_experiment(args.srt_50m, out, "0019_50m", args.sample_hz, args.camera_angle_deg, None))
    df = pd.DataFrame(res)
    df.to_csv(out / "metrics_summary.csv", index=False)
    print(df.to_string(index=False))
    print(f"\nWrote results to: {out}")
    return 0


def cmd_preprocess(args: argparse.Namespace) -> int:
    out = extract_keyframes_and_features(
        video_path=args.video,
        srt_path=args.srt,
        output_dir=args.out_dir,
        sample_hz=args.sample_hz,
        camera_angle_deg=args.camera_angle_deg,
        min_alt_m=args.min_alt_m,
        max_frames=args.max_frames,
        resize_width=args.resize_width,
    )
    print(f"Preprocessing outputs written to: {out}")
    return 0


def cmd_navigate(args: argparse.Namespace) -> int:
    out = navigate_video(
        reference_dir=args.reference_dir,
        query_video_path=args.query_video,
        output_dir=args.out_dir,
        query_srt_path=args.query_srt,
        sample_hz=args.sample_hz,
        camera_angle_deg=args.camera_angle_deg,
        min_matches=args.min_matches,
        min_score=args.min_score,
        max_frames=args.max_frames,
        resize_width=args.resize_width,
    )
    print(f"Navigation outputs written to: {out}")
    return 0


def cmd_evaluate_navigation(args: argparse.Namespace) -> int:
    out = ensure_dir(args.out_dir)
    df = pd.read_csv(args.estimated_csv)
    error_col = args.error_col
    if error_col == "center":
        errors = point_errors_m(df, "estimated_center_latitude", "estimated_center_longitude", "truth_center_latitude", "truth_center_longitude")
        df_eval = df.dropna(subset=["estimated_center_latitude", "estimated_center_longitude", "truth_center_latitude", "truth_center_longitude"]).copy()
        df_eval["error_m"] = errors.to_numpy()
    elif error_col == "center_interpolated":
        errors = point_errors_m(df, "estimated_center_latitude_interpolated", "estimated_center_longitude_interpolated", "truth_center_latitude", "truth_center_longitude")
        df_eval = df.dropna(subset=["estimated_center_latitude_interpolated", "estimated_center_longitude_interpolated", "truth_center_latitude", "truth_center_longitude"]).copy()
        df_eval["error_m"] = errors.to_numpy()
    else:
        raise ValueError("error_col must be center or center_interpolated")
    metrics = summarize_errors(errors)
    df_eval.to_csv(out / "navigation_errors.csv", index=False)
    pd.DataFrame([metrics.as_dict()]).to_csv(out / "navigation_metrics.csv", index=False)
    print(json.dumps(metrics.as_dict(), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="visual-nav", description="DJI Air 3 optical navigation assignment pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("srt-to-csv", help="Parse a DJI SRT file to CSV")
    p.add_argument("--srt", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_srt_to_csv)

    p = sub.add_parser("project", help="Run the SRT-only video-center projection experiment")
    p.add_argument("--srt", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--label", default="experiment")
    p.add_argument("--sample-hz", type=float, default=1.0)
    p.add_argument("--camera-angle-deg", type=float, default=45.0)
    p.add_argument("--min-alt-m", type=float, default=None)
    p.set_defaults(func=cmd_project)

    p = sub.add_parser("run-air3-srt", help="Run the final SRT-only experiment on both DJI Air 3 SRT files")
    p.add_argument("--srt-120m", default="data/raw/DJI_20260427152226_0017_D.SRT")
    p.add_argument("--srt-50m", default="data/raw/DJI_20260427152735_0019_D.SRT")
    p.add_argument("--out-dir", default="outputs/final_results")
    p.add_argument("--sample-hz", type=float, default=1.0)
    p.add_argument("--camera-angle-deg", type=float, default=45.0)
    p.add_argument("--min-alt-120m", type=float, default=110.0)
    p.set_defaults(func=cmd_run_air3_srt)

    p = sub.add_parser("preprocess", help="Build visual reference map from video + SRT")
    p.add_argument("--video", required=True)
    p.add_argument("--srt", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--sample-hz", type=float, default=1.0)
    p.add_argument("--camera-angle-deg", type=float, default=45.0)
    p.add_argument("--min-alt-m", type=float, default=None)
    p.add_argument("--max-frames", type=int, default=None)
    p.add_argument("--resize-width", type=int, default=960)
    p.set_defaults(func=cmd_preprocess)

    p = sub.add_parser("navigate", help="Run visual navigation on a query video without using query GNSS")
    p.add_argument("--reference-dir", required=True)
    p.add_argument("--query-video", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--query-srt", default=None, help="Optional, evaluation only")
    p.add_argument("--sample-hz", type=float, default=1.0)
    p.add_argument("--camera-angle-deg", type=float, default=45.0)
    p.add_argument("--min-matches", type=int, default=14)
    p.add_argument("--min-score", type=float, default=0.15)
    p.add_argument("--max-frames", type=int, default=None)
    p.add_argument("--resize-width", type=int, default=960)
    p.set_defaults(func=cmd_navigate)

    p = sub.add_parser("evaluate-navigation", help="Evaluate estimated path against SRT-derived ground truth")
    p.add_argument("--estimated-csv", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--error-col", default="center", choices=["center", "center_interpolated"])
    p.set_defaults(func=cmd_evaluate_navigation)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
