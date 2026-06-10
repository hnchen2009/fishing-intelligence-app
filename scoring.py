"""Fishing-zone scoring functions."""

from __future__ import annotations

import numpy as np
import pandas as pd

from catch_log import history_adjustments
from species import get_species_profile


def _range_score(value: float, preferred: tuple[float, float], tolerance: float) -> float:
    low, high = preferred
    if low <= value <= high:
        return 1.0
    distance = low - value if value < low else value - high
    return max(0.0, 1.0 - distance / tolerance)


def _target_score(value: float, target: float, tolerance: float) -> float:
    return max(0.0, 1.0 - abs(value - target) / tolerance)


def _angular_difference(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def score_zones(
    zones: pd.DataFrame,
    weather: dict,
    species: str,
    catch_log: pd.DataFrame | None = None,
    lake: str = "Jordan Lake",
) -> pd.DataFrame:
    """Score each zone from 0 to 100 and return a ranked copy."""
    profile = get_species_profile(species)
    scored = zones.copy()
    suitability_column = species.lower().replace(" ", "_")
    if suitability_column not in scored:
        scored[suitability_column] = 0.65
    suitability_scores = pd.to_numeric(
        scored[suitability_column], errors="coerce"
    ).fillna(0.65).clip(0, 1)

    depth = scored["depth_ft"].astype(float)
    depth_scores = depth.apply(
        lambda value: _range_score(value, profile["preferred_depth_ft"], tolerance=15)
    )
    temp_score = _range_score(
        weather["temperature_f"], profile["preferred_temp_f"], tolerance=20
    )
    wind_score = _target_score(
        weather["wind_speed_mph"], profile["wind_preference_mph"], tolerance=16
    )
    cloud_score = _target_score(
        weather["cloud_cover_pct"], profile["cloud_preference"], tolerance=75
    )
    pressure_score = _target_score(weather["pressure_hpa"], 1015, tolerance=28)
    rain_score = max(0.25, 1.0 - max(0.0, weather["precipitation_in"] - 0.15) / 1.25)
    humidity_score = _target_score(weather["humidity_pct"], 70, tolerance=60)

    structure_scores = scored["structure"].str.lower().map(profile["structure"]).fillna(0.45)
    wind_alignment = scored["exposure_deg"].astype(float).apply(
        lambda bearing: 1.0 - _angular_difference(bearing, weather["wind_direction_deg"]) / 180
    )
    productive_wind = wind_alignment * wind_score

    raw = (
        0.23 * depth_scores
        + 0.17 * structure_scores
        + 0.15 * suitability_scores
        + 0.12 * productive_wind
        + 0.11 * temp_score
        + 0.08 * cloud_score
        + 0.06 * pressure_score
        + 0.05 * rain_score
        + 0.03 * humidity_score
    )

    scored["species_suitability_pct"] = np.rint(suitability_scores * 100).astype(int)
    history_points, history_samples = history_adjustments(
        scored,
        catch_log if catch_log is not None else pd.DataFrame(),
        species,
        weather,
        lake=lake,
    )
    scored["history_adjustment"] = history_points.round(1)
    scored["history_samples"] = history_samples
    scored["score"] = np.clip(
        np.rint(raw * 100 + scored["history_adjustment"]), 0, 100
    ).astype(int)
    scored["rank"] = scored["score"].rank(method="first", ascending=False).astype(int)
    scored["reason"] = scored.apply(
        lambda row: _build_reason(row, profile, weather), axis=1
    )
    return scored.sort_values(["score", "name"], ascending=[False, True]).reset_index(drop=True)


def _build_reason(row: pd.Series, profile: dict, weather: dict) -> str:
    low, high = profile["preferred_depth_ft"]
    reasons = []
    if low <= row["depth_ft"] <= high:
        reasons.append("preferred depth")
    if profile["structure"].get(str(row["structure"]).lower(), 0) >= 0.8:
        reasons.append(f"strong {row['structure']} structure")
    if row["species_suitability_pct"] >= 85:
        reasons.append("high local species suitability")
    if row["history_adjustment"] >= 1:
        reasons.append(f"catch history +{row['history_adjustment']:.1f}")
    elif row["history_adjustment"] <= -1:
        reasons.append(f"catch history {row['history_adjustment']:.1f}")
    if _angular_difference(row["exposure_deg"], weather["wind_direction_deg"]) <= 60:
        reasons.append("wind-facing water")
    return ", ".join(reasons) if reasons else "secondary habitat under current conditions"
