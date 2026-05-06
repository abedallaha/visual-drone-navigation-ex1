from pathlib import Path

from visual_nav.srt_parser import parse_srt, sample_by_time
from visual_nav.projection import add_course_and_projection, horizontal_offset_m


def test_horizontal_offset_45_degrees():
    assert abs(horizontal_offset_m(50.0, 45.0) - 50.0) < 1e-6


def test_parse_air3_srt_files_exist_and_project():
    root = Path(__file__).resolve().parents[1]
    srt = root / "data" / "raw" / "DJI_20260427152735_0019_D.SRT"
    df = parse_srt(srt)
    assert len(df) > 100
    sampled = sample_by_time(df, sample_hz=1)
    projected = add_course_and_projection(sampled, camera_angle_deg=45)
    assert "center_latitude" in projected.columns
    assert projected["rel_alt_m"].median() > 40
