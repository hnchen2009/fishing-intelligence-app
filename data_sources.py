"""Cached public internet data sources for supported lakes."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import geopandas as gpd
import requests
import streamlit as st

from contours import load_contours
from weather import fetch_daily_weather

USGS_IV_URL = "https://waterservices.usgs.gov/nwis/iv/"

LAKE_SOURCES = {
    "Jordan Lake": {
        "coordinates": (35.735, -79.050),
        "weather": "Open-Meteo",
        "water_data": "USGS if station exists",
        "usgs_name_keywords": ("JORDAN LAKE",),
        # Add a verified public bathymetric GeoJSON, ZIP shapefile, FeatureServer,
        # or queryable MapServer URL here when an authoritative source is found.
        "contour_url": None,
        # Lowrance AT5 package downloaded for Jordan Lake. Standard vector files
        # placed in this directory will be loaded automatically.
        "local_contour_path": (
            "map_screenshots/d271ef57-cb2b-4c83-8df8-52113e7779c6"
        ),
        "external_chart_url": (
            "https://fishing-app.gpsnauticalcharts.com/i-boating-fishing-web-app/"
            "fishing-marine-charts-navigation.html"
            "?title=B+Everett+Jordan+Lake+boating+app#12.18/35.7267/-79.0363"
        ),
        "pool_elevation_ft": 216.0,
    },
    "Falls Lake": {
        "coordinates": (36.010, -78.690),
        "weather": "Open-Meteo",
        "water_data": "USGS if station exists",
        "usgs_name_keywords": ("FALLS LAKE",),
        # Add a verified public bathymetric GeoJSON, ZIP shapefile, FeatureServer,
        # or queryable MapServer URL here when an authoritative source is found.
        "contour_url": None,
        "external_chart_url": None,
        "pool_elevation_ft": 251.5,
    },
    "Harris Lake": {
        "coordinates": (35.620, -78.930),
        "weather": "Open-Meteo",
        "water_data": "USGS if station exists",
        "usgs_name_keywords": ("HARRIS LAKE", "SHEARON HARRIS", "BUCKHORN CREEK"),
        # Add a verified public contour URL here if one becomes available.
        "contour_url": None,
        # Local uploads may be standard vectors or a Lowrance AT5 package.
        "local_contour_path": (
            "map_screenshots/aec9eb88-7a74-41dd-acf4-db804caf62eb"
        ),
        "pool_elevation_ft": 220.0,
    },
}


@st.cache_data(ttl=1800, show_spinner=False)
def get_weather(lake_name: str, forecast_date: date) -> tuple[dict, bool, str]:
    """Load and cache one lake's Open-Meteo daily forecast."""
    source = LAKE_SOURCES[lake_name]
    latitude, longitude = source["coordinates"]
    return fetch_daily_weather(latitude, longitude, forecast_date)


@st.cache_data(ttl=900, show_spinner=False)
def get_usgs_water_data(lake_name: str) -> tuple[dict | None, str]:
    """Load the nearest current USGS water temperature and level observations."""
    source = LAKE_SOURCES[lake_name]
    latitude, longitude = source["coordinates"]
    margin = 0.15
    params = {
        "format": "json",
        "bBox": (
            f"{longitude - margin:.6f},{latitude - margin:.6f},"
            f"{longitude + margin:.6f},{latitude + margin:.6f}"
        ),
        "parameterCd": "00010,00065,62614",
        "siteStatus": "active",
    }

    try:
        response = requests.get(USGS_IV_URL, params=params, timeout=15)
        if response.status_code == 404:
            return None, "USGS water data unavailable near this lake"
        response.raise_for_status()
        series = response.json().get("value", {}).get("timeSeries", [])
        if not series:
            return None, "USGS water data unavailable near this lake"

        observations = {}
        for parameter_code in ("00010", "62614", "00065"):
            nearest = _nearest_series(
                series,
                parameter_code,
                latitude,
                longitude,
                source.get("usgs_name_keywords", ()),
            )
            if nearest is None:
                continue
            parsed = _parse_series(nearest)
            if parsed is None:
                continue
            observations[parameter_code] = parsed

        if not observations:
            return None, "USGS water data unavailable near this lake"

        result = {
            "station_name": None,
            "station_number": None,
            "water_temperature_f": None,
            "water_level_ft": None,
            "water_level_type": None,
            "observed_at": None,
        }
        if "00010" in observations:
            temperature = observations["00010"]
            result["water_temperature_f"] = temperature["value"] * 9 / 5 + 32
            result["observed_at"] = temperature["observed_at"]

        level = observations.get("62614") or observations.get("00065")
        if level:
            result["water_level_ft"] = level["value"]
            result["water_level_type"] = (
                "Lake elevation" if "62614" in observations else "Gage height"
            )
            result["observed_at"] = result["observed_at"] or level["observed_at"]
        used_observations = [
            item for item in (observations.get("00010"), level) if item is not None
        ]
        result["station_name"] = "; ".join(
            dict.fromkeys(item["station_name"] for item in used_observations)
        )
        result["station_number"] = ", ".join(
            dict.fromkeys(item["station_number"] for item in used_observations)
        )
        return result, "USGS water data loaded"
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        return None, f"USGS water data unavailable: {exc}"


@st.cache_data(ttl=86400, show_spinner=False)
def get_contours(lake_name: str) -> tuple[gpd.GeoDataFrame | None, str]:
    """Download and cache a configured verified public contour dataset."""
    source = LAKE_SOURCES[lake_name]
    contour_url = source.get("contour_url")
    local_contour_path = source.get("local_contour_path")
    if local_contour_path:
        local_result = _load_local_contour_source(
            Path(__file__).resolve().parent / local_contour_path,
            source,
            lake_name,
        )
        if local_result is not None:
            return local_result
    if not contour_url:
        return (
            None,
            f"No verified public contour dataset configured for {lake_name}; "
            "using fishing-zone data only",
        )

    contours, status = load_contours(
        public_url=contour_url,
        value_mode="Auto detect",
        units="Auto detect",
        pool_elevation_ft=float(source.get("pool_elevation_ft", 0)),
        bbox=_lake_bbox(source["coordinates"]),
    )
    if contours is None:
        return None, f"Public contours unavailable; using fishing-zone data only. {status}"
    return contours, status


def _load_local_contour_source(
    path: Path,
    source: dict,
    lake_name: str,
) -> tuple[gpd.GeoDataFrame | None, str] | None:
    if not path.exists():
        return None, f"Configured local contour path was not found: {path}"

    candidates = []
    if path.is_file():
        candidates = [path]
    else:
        for pattern in ("*.geojson", "*.json", "*.shp", "*.zip"):
            candidates.extend(path.glob(pattern))

    if candidates:
        contours, status = load_contours(
            path_value=str(candidates[0]),
            value_mode="Auto detect",
            units="Auto detect",
            pool_elevation_ft=float(source.get("pool_elevation_ft", 0)),
            bbox=_lake_bbox(source["coordinates"]),
        )
        if contours is None:
            return None, f"Local contours unavailable; using fishing-zone data only. {status}"
        return contours, status

    at5_files = list(path.glob("*.at5")) if path.is_dir() else []
    if at5_files:
        return (
            None,
            f"{lake_name} AT5 chart package detected, but Lowrance AT5 is not "
            "readable by GeoPandas. Export contours to GeoJSON or shapefile "
            "in the same folder; using fishing-zone data only.",
        )
    return None, "No supported contour file found; using fishing-zone data only"


def _nearest_series(
    series: list[dict],
    parameter_code: str,
    latitude: float,
    longitude: float,
    preferred_name_keywords: tuple[str, ...],
) -> dict | None:
    matches = []
    for item in series:
        code = str(item.get("variable", {}).get("variableCode", [{}])[0].get("value", ""))
        if code != parameter_code:
            continue
        location = (
            item.get("sourceInfo", {})
            .get("geoLocation", {})
            .get("geogLocation", {})
        )
        site_latitude = location.get("latitude")
        site_longitude = location.get("longitude")
        if site_latitude is None or site_longitude is None:
            continue
        distance = _haversine_miles(
            latitude, longitude, float(site_latitude), float(site_longitude)
        )
        site_name = str(item.get("sourceInfo", {}).get("siteName", "")).upper()
        preferred = any(keyword in site_name for keyword in preferred_name_keywords)
        matches.append((not preferred, distance, item))
    if not matches:
        return None
    preferred_matches = [match for match in matches if not match[0]]
    if preferred_name_keywords:
        return (
            min(preferred_matches, key=lambda match: match[1])[2]
            if preferred_matches
            else None
        )
    return min(matches, key=lambda match: match[1])[2]


def _lake_bbox(coordinates: tuple[float, float], margin: float = 0.12) -> str:
    latitude, longitude = coordinates
    return (
        f"{longitude - margin:.6f},{latitude - margin:.6f},"
        f"{longitude + margin:.6f},{latitude + margin:.6f}"
    )


def _parse_series(series: dict) -> dict | None:
    values = series.get("values", [{}])[0].get("value", [])
    if not values:
        return None
    latest = None
    for candidate in reversed(values):
        try:
            if float(candidate["value"]) > -999000:
                latest = candidate
                break
        except (KeyError, TypeError, ValueError):
            continue
    if latest is None:
        return None
    site_codes = series.get("sourceInfo", {}).get("siteCode", [{}])
    return {
        "value": float(latest["value"]),
        "observed_at": latest.get("dateTime"),
        "station_name": str(series.get("sourceInfo", {}).get("siteName", "USGS station")),
        "station_number": str(site_codes[0].get("value", "unknown")),
    }


def _haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_miles = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    value = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return radius_miles * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))
