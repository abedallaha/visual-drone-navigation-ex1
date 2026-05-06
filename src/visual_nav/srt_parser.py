"""DJI SRT telemetry parser.

The DJI SRT files are subtitle files where each block contains one video-frame
interval and a line of telemetry fields.  This module parses the fields required
for the assignment: frame number, timestamp, latitude, longitude, relative
altitude, absolute altitude, focal length, and exposure metadata when present.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import re
from typing import Iterable, Optional

import pandas as pd

TIME_RANGE_RE = re.compile(
    r"(?P<start>\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(?P<end>\d{2}:\d{2}:\d{2},\d{3})"
)
FRAME_RE = re.compile(r"FrameCnt:\s*(?P<frame>\d+)\s*,\s*DiffTime:\s*(?P<diff>\d+)ms")
DATETIME_RE = re.compile(r"(?P<dt>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d{3})")
BRACKET_RE = re.compile(r"\[(?P<key>[a-zA-Z_]+):\s*(?P<val>[^\]]+)\]")
REL_ABS_RE = re.compile(
    r"\[rel_alt:\s*(?P<rel>[-+]?\d+(?:\.\d+)?)\s+abs_alt:\s*(?P<abs>[-+]?\d+(?:\.\d+)?)\]"
)


@dataclass(frozen=True)
class SrtRecord:
    frame_index: int
    video_time_s: float
    video_start: str
    video_end: str
    timestamp: datetime
    diff_time_ms: Optional[int]
    latitude: float
    longitude: float
    rel_alt_m: float
    abs_alt_m: float
    focal_len_mm: Optional[float] = None
    iso: Optional[float] = None
    shutter_s: Optional[str] = None
    fnum: Optional[float] = None
    ev: Optional[float] = None


def _time_to_seconds(s: str) -> float:
    hh, mm, rest = s.split(":")
    ss, ms = rest.split(",")
    return int(hh) * 3600 + int(mm) * 60 + int(ss) + int(ms) / 1000.0


def _to_float(value: str) -> Optional[float]:
    try:
        return float(value.strip())
    except (TypeError, ValueError):
        return None


def _parse_block(block: str) -> Optional[SrtRecord]:
    t = TIME_RANGE_RE.search(block)
    f = FRAME_RE.search(block)
    d = DATETIME_RE.search(block)
    ra = REL_ABS_RE.search(block)
    if not (t and f and d and ra):
        return None

    fields = {m.group("key"): m.group("val").strip() for m in BRACKET_RE.finditer(block)}
    lat = _to_float(fields.get("latitude", ""))
    lon = _to_float(fields.get("longitude", ""))
    if lat is None or lon is None:
        return None

    return SrtRecord(
        frame_index=int(f.group("frame")),
        video_time_s=_time_to_seconds(t.group("start")),
        video_start=t.group("start"),
        video_end=t.group("end"),
        timestamp=datetime.strptime(d.group("dt"), "%Y-%m-%d %H:%M:%S.%f"),
        diff_time_ms=int(f.group("diff")),
        latitude=lat,
        longitude=lon,
        rel_alt_m=float(ra.group("rel")),
        abs_alt_m=float(ra.group("abs")),
        focal_len_mm=_to_float(fields.get("focal_len", "")),
        iso=_to_float(fields.get("iso", "")),
        shutter_s=fields.get("shutter"),
        fnum=_to_float(fields.get("fnum", "")),
        ev=_to_float(fields.get("ev", "")),
    )


def parse_srt(path: str | Path) -> pd.DataFrame:
    """Parse a DJI SRT telemetry file into a pandas DataFrame."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\n\s*\n", text.strip())
    rows = []
    for block in blocks:
        rec = _parse_block(block)
        if rec is not None:
            rows.append(rec.__dict__)

    if not rows:
        raise ValueError(f"No DJI telemetry records were parsed from {path}")

    df = pd.DataFrame(rows).sort_values("frame_index").reset_index(drop=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["source_file"] = Path(path).name
    return df


def sample_by_time(df: pd.DataFrame, sample_hz: float = 1.0) -> pd.DataFrame:
    """Downsample records to at most one sample per time bin.

    DJI SRT is often one entry per video frame.  For a navigation experiment we
    typically use 1-2 Hz keyframes to keep runtime and output readable.
    """
    if sample_hz <= 0:
        return df.copy()
    period_s = 1.0 / sample_hz
    sampled = df.copy()
    sampled["sample_bin"] = (sampled["video_time_s"] / period_s).astype(int)
    sampled = sampled.groupby("sample_bin", as_index=False).first()
    return sampled.drop(columns=["sample_bin"]).reset_index(drop=True)
