"""Rule-based lure recommendations."""

from __future__ import annotations

import pandas as pd

from catch_log import best_historical_lure


def recommend_lure(
    species: str,
    weather: dict,
    zone: dict,
    catch_log: pd.DataFrame | None = None,
    lake: str = "Jordan Lake",
) -> dict:
    """Recommend lure attributes from species, weather, and zone depth."""
    species = species.lower()
    cloudy = weather["cloud_cover_pct"] >= 60
    muddy = weather["precipitation_in"] >= 0.35
    windy = weather["wind_speed_mph"] >= 12
    deep = float(zone["depth_ft"]) >= 15

    base = {
        "crappie": ("Jig / soft plastic", '1/16-1/8 oz, 2"', "slow"),
        "largemouth bass": ("Soft-plastic worm", '3/16-3/8 oz, 5-7"', "moderate"),
        "catfish": ("Carolina-rigged cut bait", "1-2 oz, 2-4 in", "stationary/slow"),
        "bluegill": ("Micro jig / grub", '1/32-1/16 oz, 1-1.5"', "very slow"),
    }
    lure_type, size, retrieve = base[species]

    if species == "largemouth bass" and windy:
        lure_type, size, retrieve = "Spinnerbait", "3/8-1/2 oz", "moderate-fast"
    elif species == "crappie" and deep:
        lure_type, size, retrieve = "Vertical jig / minnow", '1/8 oz, 2"', "slow vertical"
    elif species == "catfish" and weather["temperature_f"] < 65:
        lure_type, retrieve = "Carolina-rigged cut bait", "stationary"
    elif species == "bluegill" and weather["temperature_f"] >= 72 and not windy:
        lure_type, retrieve = "Small popper", "slow with pauses"

    if muddy:
        color = "chartreuse/orange"
    elif cloudy:
        color = "black/blue or dark natural"
    else:
        color = "natural shad, green pumpkin, or silver"

    recommendation = {
        "type": lure_type,
        "size": size,
        "color": color,
        "retrieve": retrieve,
        "score": 65,
        "source": "Species and weather rules",
    }
    historical = best_historical_lure(
        catch_log if catch_log is not None else pd.DataFrame(),
        species,
        weather,
        zone,
        lake=lake,
    )
    if historical:
        historical["source"] = (
            f"Catch history: {historical['history_samples']} similar logs, "
            f"{historical['history_success_pct']}% positive"
        )
        return historical
    return recommendation
