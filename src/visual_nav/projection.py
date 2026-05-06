"""Ground projection of the video center ray.

The DJI Air 3 assignment video was defined as 45 degrees.  Because the supplied
SRT files do not expose drone yaw or gimbal yaw, the default horizontal direction
is estimated from course-over-ground.  This is documented as a limitation and is
used only in the preliminary experiment and evaluation ground truth generation.
"""

from __future__ import annotations

import math
from typing import Optional

import pandas as pd

from .geo import course_over_ground_deg, destination_point, haversine_m


def horizontal_offset_m(rel_alt_m: float, camera_angle_deg: float, angle_mode: str = "from_nadir") -> float:
    """Compute horizontal distance from drone nadir point to the viewed center.

    Parameters
    ----------
    rel_alt_m:
        Relative altitude above takeoff/ground approximation.
    camera_angle_deg:
        Camera tilt angle.  If angle_mode='from_nadir', 0 means straight down and
        45 means the ground intersection is alt*tan(45).  If angle_mode='from_horizon',
        90 means straight down and 45 gives alt/tan(45).  For 45 degrees both
        conventions are numerically identical.
    """
    angle = math.radians(abs(camera_angle_deg))
    if angle_mode == "from_nadir":
        return max(0.0, float(rel_alt_m)) * math.tan(angle)
    if angle_mode == "from_horizon":
        tanv = math.tan(angle)
        if abs(tanv) < 1e-9:
            return float("inf")
        return max(0.0, float(rel_alt_m)) / tanv
    raise ValueError("angle_mode must be 'from_nadir' or 'from_horizon'")


def add_course_and_projection(
    telemetry: pd.DataFrame,
    camera_angle_deg: float = 45.0,
    angle_mode: str = "from_nadir",
    min_move_m: float = 0.3,
) -> pd.DataFrame:
    """Add heading and projected video-center coordinates to a telemetry frame."""
    df = telemetry.copy().reset_index(drop=True)
    bearings: list[Optional[float]] = []
    distances: list[float] = []
    last_bearing: Optional[float] = None

    n = len(df)
    for i in range(n):
        if i < n - 1:
            lat2 = float(df.loc[i + 1, "latitude"])
            lon2 = float(df.loc[i + 1, "longitude"])
            dist = haversine_m(float(df.loc[i, "latitude"]), float(df.loc[i, "longitude"]), lat2, lon2)
            brg = course_over_ground_deg(float(df.loc[i, "latitude"]), float(df.loc[i, "longitude"]), lat2, lon2, min_move_m=min_move_m)
        elif i > 0:
            dist = haversine_m(float(df.loc[i - 1, "latitude"]), float(df.loc[i - 1, "longitude"]), float(df.loc[i, "latitude"]), float(df.loc[i, "longitude"]),)
            brg = last_bearing
        else:
            dist = 0.0
            brg = None

        if brg is None:
            brg = last_bearing
        else:
            last_bearing = brg
        bearings.append(brg)
        distances.append(dist)

    df["course_deg"] = bearings
    df["ground_step_m"] = distances
    offsets = [horizontal_offset_m(v, camera_angle_deg, angle_mode) for v in df["rel_alt_m"].to_numpy()]
    df["camera_angle_deg"] = camera_angle_deg
    df["ground_offset_m"] = offsets

    proj_lats = []
    proj_lons = []
    valid = []
    for row, offset in zip(df.itertuples(index=False), offsets):
        if row.course_deg is None or pd.isna(row.course_deg):
            proj_lats.append(float("nan"))
            proj_lons.append(float("nan"))
            valid.append(False)
            continue
        plat, plon = destination_point(float(row.latitude), float(row.longitude), float(row.course_deg), float(offset))
        proj_lats.append(plat)
        proj_lons.append(plon)
        valid.append(True)
    df["center_latitude"] = proj_lats
    df["center_longitude"] = proj_lons
    df["projection_valid"] = valid
    return df
