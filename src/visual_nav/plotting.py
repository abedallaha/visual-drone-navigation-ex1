"""Matplotlib plots for reports and presentations."""

from __future__ import annotations

from pathlib import Path
import pandas as pd


def plot_paths(df: pd.DataFrame, out_path: str | Path, title: str) -> Path:
    import matplotlib.pyplot as plt

    out = Path(out_path)
    plt.figure(figsize=(8, 6))
    plt.plot(df["longitude"], df["latitude"], label="Captured drone GNSS path")
    valid = df.dropna(subset=["center_longitude", "center_latitude"])
    plt.plot(valid["center_longitude"], valid["center_latitude"], label="Projected video-center path")
    plt.xlabel("Longitude")
    plt.ylabel("Latitude")
    plt.title(title)
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out, dpi=180)
    plt.close()
    return out


def plot_offset(df: pd.DataFrame, out_path: str | Path, title: str) -> Path:
    import matplotlib.pyplot as plt

    out = Path(out_path)
    plt.figure(figsize=(9, 4))
    plt.plot(df["video_time_s"], df["ground_offset_m"], label="Ground offset from altitude and camera angle")
    plt.plot(df["video_time_s"], df["rel_alt_m"], label="Relative altitude")
    plt.xlabel("Video time [s]")
    plt.ylabel("Meters")
    plt.title(title)
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out, dpi=180)
    plt.close()
    return out


def plot_error(df: pd.DataFrame, out_path: str | Path, title: str, error_col: str = "projection_to_drone_error_m") -> Path:
    import matplotlib.pyplot as plt

    out = Path(out_path)
    plt.figure(figsize=(9, 4))
    plt.plot(df["video_time_s"], df[error_col])
    plt.xlabel("Video time [s]")
    plt.ylabel("Error [m]")
    plt.title(title)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out, dpi=180)
    plt.close()
    return out
