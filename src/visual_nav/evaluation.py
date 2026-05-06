"""Evaluation metrics for projected and estimated paths."""

from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np
import pandas as pd

from .geo import haversine_m


@dataclass(frozen=True)
class PathMetrics:
    count: int
    mae_m: float
    rmse_m: float
    median_m: float
    cep50_m: float
    p95_m: float
    max_m: float

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def point_errors_m(
    df: pd.DataFrame,
    est_lat_col: str,
    est_lon_col: str,
    truth_lat_col: str,
    truth_lon_col: str,
) -> pd.Series:
    errors = []
    for row in df.dropna(subset=[est_lat_col, est_lon_col, truth_lat_col, truth_lon_col]).itertuples(index=False):
        errors.append(
            haversine_m(
                float(getattr(row, est_lat_col)),
                float(getattr(row, est_lon_col)),
                float(getattr(row, truth_lat_col)),
                float(getattr(row, truth_lon_col)),
            )
        )
    return pd.Series(errors, dtype=float)


def summarize_errors(errors: pd.Series | np.ndarray | list[float]) -> PathMetrics:
    arr = np.asarray(errors, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return PathMetrics(0, math.nan, math.nan, math.nan, math.nan, math.nan, math.nan)
    return PathMetrics(
        count=int(len(arr)),
        mae_m=float(np.mean(np.abs(arr))),
        rmse_m=float(np.sqrt(np.mean(arr ** 2))),
        median_m=float(np.median(arr)),
        cep50_m=float(np.percentile(arr, 50)),
        p95_m=float(np.percentile(arr, 95)),
        max_m=float(np.max(arr)),
    )


def projection_vs_drone_metrics(projected: pd.DataFrame) -> tuple[pd.DataFrame, PathMetrics]:
    """Compare projected video-center path to the captured drone GNSS path.

    This is a geometric baseline requested by the assignment.  The values are not
    expected to be zero: a forward-looking camera at 45 degrees looks roughly one
    altitude ahead of the drone.
    """
    df = projected.copy()
    values = []
    for row in df.itertuples(index=False):
        try:
            if any(pd.isna(v) for v in [row.center_latitude, row.center_longitude, row.latitude, row.longitude]):
                values.append(math.nan)
            else:
                values.append(haversine_m(float(row.center_latitude), float(row.center_longitude), float(row.latitude), float(row.longitude)))
        except AttributeError:
            values.append(math.nan)
    df["projection_to_drone_error_m"] = values
    return df, summarize_errors(df["projection_to_drone_error_m"])
