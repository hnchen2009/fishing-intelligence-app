"""Import and normalize vector lake contour data."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import geopandas as gpd
import pandas as pd
import requests

DEPTH_FIELDS = [
    "depth_ft", "depth", "depthfeet", "depth_feet", "contour_depth",
    "dep_ft", "depth_m", "depthmeter", "depth_meters", "dep_m",
]
ELEVATION_FIELDS = [
    "elevation", "elev", "elev_ft", "elevation_ft", "contour",
    "contour_ft", "elev_m", "elevation_m", "contour_m",
]
JORDAN_LAKE_BBOX = "-79.15,35.64,-78.95,35.83"


def load_contours(
    path_value: str | None = None,
    uploaded_files: Iterable | None = None,
    public_url: str | None = None,
    value_mode: str = "Auto detect",
    units: str = "Auto detect",
    pool_elevation_ft: float = 216.0,
    bbox: str = JORDAN_LAKE_BBOX,
) -> tuple[gpd.GeoDataFrame | None, str]:
    """Load contour vectors from one selected source and normalize depth."""
    try:
        if uploaded_files:
            raw, source = _read_uploads(list(uploaded_files))
        elif public_url:
            raw, source = _read_public_url(public_url, bbox)
        elif path_value:
            path = Path(path_value).expanduser()
            if not path.exists():
                raise FileNotFoundError(f"Contour file not found: {path}")
            raw, source = gpd.read_file(path), path.name
        else:
            return None, "No bathymetric contour overlay loaded"

        contours, field, interpretation = normalize_contours(
            raw,
            value_mode=value_mode,
            units=units,
            pool_elevation_ft=pool_elevation_ft,
        )
        return (
            contours,
            f"Loaded {len(contours):,} contours from {source}; "
            f"{field} interpreted as {interpretation}",
        )
    except Exception as exc:
        return None, f"Contour data could not be loaded: {exc}"


def normalize_contours(
    frame: gpd.GeoDataFrame,
    value_mode: str,
    units: str,
    pool_elevation_ft: float,
) -> tuple[gpd.GeoDataFrame, str, str]:
    """Return WGS84 vector features with a numeric depth_ft property."""
    if frame.empty:
        raise ValueError("the contour dataset contains no features")
    if "geometry" not in frame or frame.geometry.isna().all():
        raise ValueError("the contour dataset has no usable geometry")

    contours = frame.copy()
    contours = contours.loc[contours.geometry.notna() & ~contours.geometry.is_empty].copy()
    if contours.crs:
        contours = contours.to_crs(epsg=4326)
    else:
        contours = contours.set_crs(epsg=4326)

    mode = value_mode.lower()
    if mode.startswith("depth"):
        field = _find_numeric_field(
            contours, DEPTH_FIELDS + ["contour", "contour_ft", "contour_m", "value"]
        )
        interpretation = "water depth"
    elif mode.startswith("elevation"):
        field = _find_numeric_field(contours, ELEVATION_FIELDS + ["value"])
        interpretation = "bottom elevation"
    else:
        field = _find_numeric_field(contours, DEPTH_FIELDS)
        interpretation = "water depth"
        if field is None:
            field = _find_numeric_field(contours, ELEVATION_FIELDS)
            interpretation = "bottom elevation"

    if field is None:
        available = ", ".join(str(column) for column in contours.columns if column != "geometry")
        raise ValueError(
            "no recognized numeric depth/elevation field. "
            f"Available fields: {available or 'none'}"
        )

    values = pd.to_numeric(contours[field], errors="coerce")
    contours = contours.loc[values.notna()].copy()
    values = values.loc[values.notna()].astype(float)
    resolved_units = _resolve_units(field, units)
    values_ft = values * 3.28084 if resolved_units == "meters" else values

    if interpretation == "bottom elevation":
        contours["depth_ft"] = pool_elevation_ft - values_ft
        contours = contours.loc[contours["depth_ft"] >= 0].copy()
    else:
        contours["depth_ft"] = values_ft.abs()

    if contours.empty:
        raise ValueError("no non-negative lake depths remained after conversion")
    contours["depth_ft"] = contours["depth_ft"].round(1)
    contours["source_value"] = values.loc[contours.index]
    contours["source_field"] = field
    return contours, field, f"{interpretation} in {resolved_units}"


def _find_numeric_field(frame: gpd.GeoDataFrame, candidates: list[str]) -> str | None:
    columns = {str(column).lower(): column for column in frame.columns}
    for candidate in candidates:
        if candidate in columns:
            column = columns[candidate]
            if pd.to_numeric(frame[column], errors="coerce").notna().any():
                return column
    return None


def _resolve_units(field: str, units: str) -> str:
    requested = units.lower()
    if requested.startswith("meter"):
        return "meters"
    if requested.startswith("feet"):
        return "feet"
    field_name = str(field).lower()
    if field_name.endswith("_m") or "meter" in field_name:
        return "meters"
    return "feet"


def _read_uploads(files: list) -> tuple[gpd.GeoDataFrame, str]:
    names = [Path(upload.name).name for upload in files]
    with tempfile.TemporaryDirectory(prefix="fishing-contours-") as temp_dir:
        directory = Path(temp_dir)
        for upload in files:
            destination = directory / Path(upload.name).name
            destination.write_bytes(upload.getvalue())

        zip_files = list(directory.glob("*.zip"))
        shp_files = list(directory.glob("*.shp"))
        geo_files = list(directory.glob("*.geojson")) + list(directory.glob("*.json"))
        if zip_files:
            return gpd.read_file(f"zip:///{zip_files[0].as_posix()}"), zip_files[0].name
        if shp_files:
            return gpd.read_file(shp_files[0]), shp_files[0].name
        if geo_files:
            return gpd.read_file(geo_files[0]), geo_files[0].name
    raise ValueError(f"unsupported upload set: {', '.join(names)}")


def _read_public_url(url: str, bbox: str) -> tuple[gpd.GeoDataFrame, str]:
    clean_url = url.strip().rstrip("/")
    if not clean_url.lower().startswith(("http://", "https://")):
        raise ValueError("public contour URL must start with http:// or https://")

    if "/featureserver" in clean_url.lower() or "/mapserver" in clean_url.lower():
        layer_url = _resolve_feature_layer(clean_url)
        return _query_feature_layer(layer_url, bbox), layer_url

    response = requests.get(clean_url, timeout=30)
    response.raise_for_status()
    if clean_url.lower().endswith(".zip"):
        with tempfile.TemporaryDirectory(prefix="fishing-contours-url-") as temp_dir:
            archive = Path(temp_dir) / "contours.zip"
            archive.write_bytes(response.content)
            return gpd.read_file(f"zip:///{archive.as_posix()}"), urlparse(clean_url).netloc
    payload = response.json()
    if payload.get("type") not in {"FeatureCollection", "Feature"}:
        raise ValueError("URL did not return GeoJSON features")
    features = payload.get("features", []) if payload["type"] == "FeatureCollection" else [payload]
    return (
        gpd.GeoDataFrame.from_features(features, crs="EPSG:4326"),
        urlparse(clean_url).netloc,
    )


def _resolve_feature_layer(url: str) -> str:
    tail = url.rsplit("/", 1)[-1]
    if tail.isdigit():
        return url
    response = requests.get(url, params={"f": "json"}, timeout=20)
    response.raise_for_status()
    payload = response.json()
    layers = [
        layer for layer in payload.get("layers", [])
        if not layer.get("subLayerIds")
    ]
    if not layers:
        raise ValueError("ArcGIS FeatureServer has no queryable layers")
    return f"{url}/{layers[0]['id']}"


def _query_feature_layer(layer_url: str, bbox: str) -> gpd.GeoDataFrame:
    features = []
    offset = 0
    page_size = 2000
    for _ in range(20):
        response = requests.get(
            f"{layer_url}/query",
            params={
                "where": "1=1",
                "outFields": "*",
                "returnGeometry": "true",
                "outSR": "4326",
                "f": "geojson",
                "geometry": bbox,
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
                "resultOffset": offset,
                "resultRecordCount": page_size,
            },
            timeout=45,
        )
        response.raise_for_status()
        payload = response.json()
        if "error" in payload:
            raise ValueError(payload["error"].get("message", "ArcGIS query failed"))
        page = payload.get("features", [])
        features.extend(page)
        if not page or len(page) < page_size:
            break
        offset += len(page)
    else:
        raise ValueError("ArcGIS query exceeded 40,000 features in the Jordan Lake area")
    if not features:
        raise ValueError("ArcGIS layer returned no features")
    return gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
