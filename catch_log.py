"""Persistent catch logging and history-based scoring helpers."""

from __future__ import annotations

import math
import os
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent
CATCH_LOG_PATH = PROJECT_DIR / "catch_log.csv"
LEGACY_CATCH_LOG_PATH = PROJECT_DIR / "data" / "catch_log.csv"

CATCH_COLUMNS = [
    "logged_at",
    "trip_datetime",
    "trip_date",
    "lake",
    "species",
    "location",
    "spot_name",
    "latitude",
    "longitude",
    "depth_ft",
    "lure_type",
    "lure_size",
    "lure_color",
    "retrieve_speed",
    "weather",
    "wind",
    "temperature_f",
    "wind_speed_mph",
    "wind_direction_deg",
    "humidity_pct",
    "pressure_hpa",
    "cloud_cover_pct",
    "precipitation_in",
    "caught_fish",
    "result",
    "fish_count",
    "notes",
]

RESULT_VALUES = {
    "Caught fish": 1.0,
    "Hooked/lost or strong bite": 0.65,
    "No catch": 0.0,
}


def load_catch_log(path: Path = CATCH_LOG_PATH) -> pd.DataFrame:
    """Load the catch log, returning an empty typed frame when absent."""
    if path == CATCH_LOG_PATH and not path.exists() and LEGACY_CATCH_LOG_PATH.exists():
        path = LEGACY_CATCH_LOG_PATH
    if not path.exists():
        return pd.DataFrame(columns=CATCH_COLUMNS)
    try:
        frame = pd.read_csv(path)
    except (OSError, pd.errors.ParserError):
        return pd.DataFrame(columns=CATCH_COLUMNS)
    for column in CATCH_COLUMNS:
        if column not in frame:
            frame[column] = np.nan
    frame["spot_name"] = frame["spot_name"].fillna(frame["location"])
    frame["location"] = frame["location"].fillna(frame["spot_name"])
    frame["lake"] = frame["lake"].fillna("Jordan Lake, NC")
    frame["trip_datetime"] = frame["trip_datetime"].fillna(frame["trip_date"])
    caught_from_result = frame["result"].astype(str).isin(
        ["Caught fish", "Hooked/lost or strong bite"]
    )
    frame["caught_fish"] = frame["caught_fish"].fillna(
        caught_from_result.map({True: "Yes", False: "No"})
    )
    return frame[CATCH_COLUMNS]


def append_catch(entry: dict, path: Path = CATCH_LOG_PATH) -> None:
    """Append one catch entry using an atomic file replacement."""
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_catch_log(path)
    row = {column: entry.get(column, "") for column in CATCH_COLUMNS}
    row["logged_at"] = datetime.now().isoformat(timespec="seconds")
    if not row["location"]:
        row["location"] = row["spot_name"]
    if not row["spot_name"]:
        row["spot_name"] = row["location"]
    if not row["trip_date"] and row["trip_datetime"]:
        row["trip_date"] = str(row["trip_datetime"])[:10]
    if not row["result"]:
        row["result"] = "Caught fish" if str(row["caught_fish"]).lower() == "yes" else "No catch"
    updated = pd.concat([existing, pd.DataFrame([row])], ignore_index=True)
    temporary = path.with_suffix(".tmp")
    updated.to_csv(temporary, index=False)
    os.replace(temporary, path)


def history_adjustments(
    zones: pd.DataFrame,
    catch_log: pd.DataFrame,
    species: str,
    weather: dict,
    lake: str = "Jordan Lake, NC",
) -> tuple[pd.Series, pd.Series]:
    """Calculate bounded spot-score adjustments and supporting sample counts."""
    if catch_log.empty:
        zeros = pd.Series(0.0, index=zones.index)
        return zeros, zeros.astype(int)

    history = catch_log.loc[
        catch_log["species"].astype(str).str.lower() == species.lower()
    ].copy()
    history = history.loc[history["lake"].apply(lambda value: _same_lake(value, lake))]
    if history.empty:
        zeros = pd.Series(0.0, index=zones.index)
        return zeros, zeros.astype(int)

    adjustments = []
    sample_counts = []
    for _, zone in zones.iterrows():
        weighted_outcomes = []
        weights = []
        for _, entry in history.iterrows():
            similarity = _condition_similarity(entry, zone, weather)
            if similarity < 0.18:
                continue
            outcome = RESULT_VALUES.get(str(entry.get("result")), 0.0)
            fish_count = _number(entry.get("fish_count"), 0)
            if outcome > 0:
                outcome = min(1.0, outcome + min(fish_count, 5) * 0.04)
            weighted_outcomes.append(outcome * similarity)
            weights.append(similarity)

        effective_samples = sum(weights)
        if effective_samples == 0:
            adjustments.append(0.0)
            sample_counts.append(0)
            continue

        success_rate = sum(weighted_outcomes) / effective_samples
        confidence = effective_samples / (effective_samples + 5.0)
        adjustments.append(float(np.clip((success_rate - 0.45) * 16 * confidence, -8, 8)))
        sample_counts.append(len(weights))

    return (
        pd.Series(adjustments, index=zones.index),
        pd.Series(sample_counts, index=zones.index, dtype=int),
    )


def best_historical_lure(
    catch_log: pd.DataFrame,
    species: str,
    weather: dict,
    zone: dict,
    lake: str = "Jordan Lake, NC",
) -> dict | None:
    """Return the strongest relevant lure pattern when history supports one."""
    if catch_log.empty:
        return None
    history = catch_log.loc[
        catch_log["species"].astype(str).str.lower() == species.lower()
    ].copy()
    history = history.loc[history["lake"].apply(lambda value: _same_lake(value, lake))]
    if history.empty:
        return None

    candidates: dict[tuple[str, str, str, str], dict] = {}
    for _, entry in history.iterrows():
        similarity = _condition_similarity(entry, zone, weather)
        if similarity < 0.25:
            continue
        key = (
            str(entry.get("lure_type", "")).strip(),
            str(entry.get("lure_size", "")).strip(),
            str(entry.get("lure_color", "")).strip(),
            str(entry.get("retrieve_speed", "")).strip(),
        )
        if not key[0]:
            continue
        outcome = RESULT_VALUES.get(str(entry.get("result")), 0.0)
        record = candidates.setdefault(key, {"success": 0.0, "weight": 0.0, "samples": 0})
        record["success"] += similarity * outcome
        record["weight"] += similarity
        record["samples"] += 1

    ranked = []
    for key, record in candidates.items():
        if record["weight"] < 1.0 or record["samples"] < 2:
            continue
        rate = record["success"] / record["weight"]
        confidence = record["weight"] / (record["weight"] + 2.5)
        ranked.append((rate * confidence, rate, key, record))
    if not ranked:
        return None

    _, rate, key, record = max(ranked, key=lambda item: item[0])
    if rate < 0.55:
        return None
    return {
        "type": key[0],
        "size": key[1] or "Use logged setup",
        "color": key[2] or "Use logged color",
        "retrieve": key[3] or "Use logged retrieve",
        "score": round(60 + 40 * rate * (record["weight"] / (record["weight"] + 2.5))),
        "history_samples": record["samples"],
        "history_success_pct": round(rate * 100),
    }


def _condition_similarity(entry: pd.Series, zone: dict, weather: dict) -> float:
    location_score = _location_similarity(entry, zone)
    depth_score = _numeric_similarity(entry.get("depth_ft"), zone.get("depth_ft"), 12)
    temperature_score = _numeric_similarity(
        entry.get("temperature_f"), weather.get("temperature_f"), 20
    )
    wind_score = _numeric_similarity(
        entry.get("wind_speed_mph"), weather.get("wind_speed_mph"), 15
    )
    wind_direction_score = _direction_similarity(
        entry.get("wind_direction_deg"), weather.get("wind_direction_deg")
    )
    humidity_score = _numeric_similarity(
        entry.get("humidity_pct"), weather.get("humidity_pct"), 50
    )
    pressure_score = _numeric_similarity(
        entry.get("pressure_hpa"), weather.get("pressure_hpa"), 30
    )
    cloud_score = _numeric_similarity(
        entry.get("cloud_cover_pct"), weather.get("cloud_cover_pct"), 70
    )
    precipitation_score = _numeric_similarity(
        entry.get("precipitation_in"), weather.get("precipitation_in"), 0.8
    )
    return (
        0.30 * location_score
        + 0.20 * depth_score
        + 0.13 * temperature_score
        + 0.10 * wind_score
        + 0.06 * wind_direction_score
        + 0.07 * cloud_score
        + 0.05 * precipitation_score
        + 0.05 * pressure_score
        + 0.04 * humidity_score
    )


def _location_similarity(entry: pd.Series, zone: dict) -> float:
    if str(entry.get("location", "")).strip().lower() == str(zone.get("name", "")).strip().lower():
        return 1.0
    lat1 = _number(entry.get("latitude"))
    lon1 = _number(entry.get("longitude"))
    lat2 = _number(zone.get("latitude"))
    lon2 = _number(zone.get("longitude"))
    if None in (lat1, lon1, lat2, lon2):
        return 0.2
    distance_miles = _haversine_miles(lat1, lon1, lat2, lon2)
    return max(0.0, 1.0 - distance_miles / 5.0)


def _numeric_similarity(a, b, tolerance: float) -> float:
    first = _number(a)
    second = _number(b)
    if first is None or second is None:
        return 0.5
    return max(0.0, 1.0 - abs(first - second) / tolerance)


def _direction_similarity(a, b) -> float:
    first = _number(a)
    second = _number(b)
    if first is None or second is None:
        return 0.5
    difference = abs((first - second + 180) % 360 - 180)
    return 1.0 - difference / 180


def _number(value, default=None):
    try:
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError):
        return default


def _same_lake(first, second) -> bool:
    def normalize(value) -> str:
        return (
            str(value)
            .lower()
            .replace(", nc", "")
            .replace("north carolina", "")
            .strip()
        )

    return normalize(first) == normalize(second)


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
