"""Export helpers for CSV and KML outputs."""

from __future__ import annotations

from pathlib import Path
import html
import pandas as pd


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_kml_line(
    df: pd.DataFrame,
    lat_col: str,
    lon_col: str,
    out_path: str | Path,
    name: str,
    altitude_col: str | None = None,
) -> Path:
    """Write a simple KML LineString from lat/lon columns."""
    out = Path(out_path)
    coords = []
    for row in df.dropna(subset=[lat_col, lon_col]).itertuples(index=False):
        lat = getattr(row, lat_col)
        lon = getattr(row, lon_col)
        alt = getattr(row, altitude_col) if altitude_col and hasattr(row, altitude_col) else 0
        coords.append(f"{lon:.9f},{lat:.9f},{float(alt):.3f}")

    kml = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>{html.escape(name)}</name>
    <Placemark>
      <name>{html.escape(name)}</name>
      <Style>
        <LineStyle><width>4</width></LineStyle>
      </Style>
      <LineString>
        <tessellate>1</tessellate>
        <coordinates>
          {' '.join(coords)}
        </coordinates>
      </LineString>
    </Placemark>
  </Document>
</kml>
'''
    out.write_text(kml, encoding="utf-8")
    return out


def write_points_kml(
    df: pd.DataFrame,
    lat_col: str,
    lon_col: str,
    out_path: str | Path,
    name: str,
    every: int = 1,
) -> Path:
    out = Path(out_path)
    placemarks = []
    clean = df.dropna(subset=[lat_col, lon_col]).iloc[::max(1, every)]
    for i, row in clean.reset_index(drop=True).iterrows():
        desc = ""
        if "video_time_s" in row:
            desc = f"time={row['video_time_s']:.2f}s"
        placemarks.append(
            f"""
    <Placemark><name>{i}</name><description>{html.escape(desc)}</description>
      <Point><coordinates>{row[lon_col]:.9f},{row[lat_col]:.9f},0</coordinates></Point>
    </Placemark>"""
        )
    kml = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>{html.escape(name)}</name>
    {''.join(placemarks)}
  </Document>
</kml>
'''
    out.write_text(kml, encoding="utf-8")
    return out
