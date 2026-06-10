"""Species behavior profiles used by the scoring model."""

SPECIES_PROFILES = {
    "crappie": {
        "label": "Crappie",
        "preferred_depth_ft": (8, 20),
        "preferred_temp_f": (55, 72),
        "structure": {
            "timber": 1.0, "bridge": 0.9, "channel": 0.85,
            "roadbed": 0.88, "cove": 0.7,
        },
        "cloud_preference": 65,
        "wind_preference_mph": 7,
    },
    "largemouth bass": {
        "label": "Largemouth Bass",
        "preferred_depth_ft": (3, 15),
        "preferred_temp_f": (60, 80),
        "structure": {
            "point": 1.0, "cove": 0.9, "timber": 0.85,
            "roadbed": 0.82, "channel": 0.65,
        },
        "cloud_preference": 55,
        "wind_preference_mph": 10,
    },
    "catfish": {
        "label": "Catfish",
        "preferred_depth_ft": (12, 35),
        "preferred_temp_f": (65, 85),
        "structure": {
            "channel": 1.0, "roadbed": 0.92, "bridge": 0.85,
            "timber": 0.65, "point": 0.55,
        },
        "cloud_preference": 75,
        "wind_preference_mph": 6,
    },
    "bluegill": {
        "label": "Bluegill",
        "preferred_depth_ft": (2, 12),
        "preferred_temp_f": (65, 82),
        "structure": {
            "cove": 1.0, "timber": 0.8, "point": 0.7,
            "roadbed": 0.5, "bridge": 0.45,
        },
        "cloud_preference": 45,
        "wind_preference_mph": 5,
    },
}


def get_species_profile(species: str) -> dict:
    """Return a species profile, raising a clear error for unknown values."""
    key = species.strip().lower()
    if key not in SPECIES_PROFILES:
        raise ValueError(f"Unsupported species: {species}")
    return SPECIES_PROFILES[key]
