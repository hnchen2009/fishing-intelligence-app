"""Lake-zone loading and Folium map rendering."""

from __future__ import annotations

from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
from folium.features import GeoJsonTooltip
from shapely.geometry import Point

JORDAN_LAKE_CENTER = (35.7425, -79.0160)
FALLS_LAKE_CENTER = (36.0100, -78.6900)
HARRIS_LAKE_CENTER = (35.6200, -78.9300)

SAMPLE_SPOTS = [
    {
        "name": "Farrington Point Drop", "latitude": 35.7982, "longitude": -79.0198,
        "depth_ft": 15, "depth_min_ft": 8, "depth_max_ft": 24,
        "structure": "point", "exposure_deg": 210, "wind_exposure": "Open S-SW fetch",
        "best_species": "Largemouth bass, crappie",
        "habitat": "Tapering point, 14-26 ft break, nearby creek channel and PVC habitat",
        "chart_notes": "Screenshot review shows a broad 14-26 ft point and nearby artificial habitat.",
        "source_confidence": "Moderate - landmark aligned, GPS approximate",
        "kayak_risk": "Moderate",
        "safety_notes": "Busy launch and open fetch south of the point; expect powerboat wakes.",
        "crappie": 0.82, "largemouth_bass": 0.92, "catfish": 0.70, "bluegill": 0.62,
    },
    {
        "name": "Farrington Road Bridge Pilings", "latitude": 35.7848, "longitude": -79.0169,
        "depth_ft": 22, "depth_min_ft": 12, "depth_max_ft": 32,
        "structure": "bridge", "exposure_deg": 180, "wind_exposure": "Wind funnels N-S",
        "best_species": "Crappie, catfish, largemouth bass",
        "habitat": "Bridge pilings, riprap, 10-30 ft pinch and adjacent 24-30 ft basin",
        "chart_notes": "Farrington Road narrows the channel beside Folkners Branch and steep breaks.",
        "source_confidence": "Moderate - landmark aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Current, constricted boat traffic, wakes, and wind funneling near pilings.",
        "crappie": 0.94, "largemouth_bass": 0.78, "catfish": 0.86, "bluegill": 0.50,
    },
    {
        "name": "New Hope Creek Channel Edge", "latitude": 35.8094, "longitude": -78.9988,
        "depth_ft": 38, "depth_min_ft": 24, "depth_max_ft": 54,
        "structure": "channel", "exposure_deg": 165, "wind_exposure": "Moderate S-SE fetch",
        "best_species": "Catfish, crappie, largemouth bass",
        "habitat": "Deep New Hope channel edge, 36-54 ft wall, nearby 10-24 ft shelves and PVC habitat",
        "chart_notes": "Screenshots show a deep channel spine with abrupt shelf transitions and hazards.",
        "source_confidence": "Low-moderate - regional feature aligned, GPS approximate",
        "kayak_risk": "Moderate",
        "safety_notes": "Watch inflow current and floating debris after rain; shallow flats border the channel.",
        "crappie": 0.91, "largemouth_bass": 0.84, "catfish": 0.90, "bluegill": 0.58,
    },
    {
        "name": "New Hope Protected Pocket", "latitude": 35.8037, "longitude": -79.0078,
        "depth_ft": 7, "depth_min_ft": 2, "depth_max_ft": 12,
        "structure": "cove", "exposure_deg": 45, "wind_exposure": "Sheltered except NE wind",
        "best_species": "Largemouth bass, bluegill",
        "habitat": "Protected pocket, laydowns, shallow spawning cover",
        "chart_notes": "Protected New Hope pockets show 2-14 ft water near deeper channel access.",
        "source_confidence": "Low-moderate - regional feature aligned, GPS approximate",
        "kayak_risk": "Low",
        "safety_notes": "Generally sheltered, but submerged wood and soft shoreline can complicate landing.",
        "crappie": 0.72, "largemouth_bass": 0.93, "catfish": 0.45, "bluegill": 0.91,
    },
    {
        "name": "US-64 Causeway Pilings", "latitude": 35.7380, "longitude": -79.0255,
        "depth_ft": 34, "depth_min_ft": 26, "depth_max_ft": 42,
        "structure": "bridge", "exposure_deg": 270, "wind_exposure": "Very exposed E-W causeway",
        "best_species": "Crappie, catfish, largemouth bass",
        "habitat": "Causeway crossing, 30-40 ft channel edge, steep roadbed and current seam",
        "chart_notes": "White Oak/US-64 screenshots show a sharp 30-40 ft crossing and no-wake pinch.",
        "source_confidence": "Moderate - road crossing aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Heavy boat traffic, large wakes, wind funneling, and limited room around pilings.",
        "crappie": 0.96, "largemouth_bass": 0.80, "catfish": 0.95, "bluegill": 0.42,
    },
    {
        "name": "Ebenezer Church Main Point", "latitude": 35.7038, "longitude": -79.0240,
        "depth_ft": 18, "depth_min_ft": 8, "depth_max_ft": 30,
        "structure": "point", "exposure_deg": 315, "wind_exposure": "Open N-NW main lake",
        "best_species": "Largemouth bass, crappie",
        "habitat": "Main-lake point, 8-30 ft break, clay bank and access to a 36-50 ft basin",
        "chart_notes": "Screenshots show the Ebenezer mouth falling rapidly toward the main basin.",
        "source_confidence": "Moderate - named access aligned, GPS approximate",
        "kayak_risk": "Moderate",
        "safety_notes": "Open-water exposure and launch traffic increase quickly outside nearby coves.",
        "crappie": 0.72, "largemouth_bass": 0.94, "catfish": 0.68, "bluegill": 0.68,
    },
    {
        "name": "Ebenezer Church Protected Cove", "latitude": 35.7080, "longitude": -79.0310,
        "depth_ft": 9, "depth_min_ft": 4, "depth_max_ft": 22,
        "structure": "cove", "exposure_deg": 75, "wind_exposure": "Protected from W-SW wind",
        "best_species": "Bluegill, largemouth bass, crappie",
        "habitat": "No-wake cove, 4-22 ft channel, roots, laydowns and multiple PVC habitat sites",
        "chart_notes": "Screenshots show artificial habitat along the cove channel and protected banks.",
        "source_confidence": "Moderate - named access aligned, GPS approximate",
        "kayak_risk": "Low",
        "safety_notes": "Sheltered from most fetch; stay clear of swimmers and shore recreation areas.",
        "crappie": 0.76, "largemouth_bass": 0.92, "catfish": 0.44, "bluegill": 0.96,
    },
    {
        "name": "Robeson Creek Timber Bend", "latitude": 35.7029, "longitude": -79.1003,
        "depth_ft": 11, "depth_min_ft": 4, "depth_max_ft": 20,
        "structure": "timber", "exposure_deg": 110, "wind_exposure": "Sheltered creek arm",
        "best_species": "Crappie, largemouth bass, bluegill",
        "habitat": "Sheltered creek bend, woody cover and nearby river channel",
        "chart_notes": "Not covered clearly by the supplied screenshots; retained from prior zone estimate.",
        "source_confidence": "Low - not verified from screenshots",
        "kayak_risk": "Low",
        "safety_notes": "Usually sheltered; current, rocks, and debris can increase sharply after heavy rain.",
        "crappie": 0.90, "largemouth_bass": 0.86, "catfish": 0.78, "bluegill": 0.82,
    },
    {
        "name": "Seaforth Protected Cove", "latitude": 35.7277, "longitude": -79.0370,
        "depth_ft": 14, "depth_min_ft": 6, "depth_max_ft": 24,
        "structure": "cove", "exposure_deg": 35, "wind_exposure": "Protected except N-NE wind",
        "best_species": "Bluegill, largemouth bass, crappie",
        "habitat": "Protected cove, 6-24 ft secondary points and nearby 30-40 ft channel access",
        "chart_notes": "Screenshots show shallow shelves dropping into the White Oak/Seaforth basin.",
        "source_confidence": "Moderate - named access aligned, GPS approximate",
        "kayak_risk": "Low",
        "safety_notes": "Protected near shore; watch seasonal recreation traffic and changing park access.",
        "crappie": 0.79, "largemouth_bass": 0.90, "catfish": 0.48, "bluegill": 0.94,
    },
    {
        "name": "Folkners Branch Channel Pinch", "latitude": 35.7805, "longitude": -79.0255,
        "depth_ft": 22, "depth_min_ft": 10, "depth_max_ft": 30,
        "structure": "channel", "exposure_deg": 205, "wind_exposure": "Moderate S-SW fetch",
        "best_species": "Crappie, largemouth bass, catfish",
        "habitat": "Creek-mouth pinch, 10-30 ft breaks, road crossing and nearby PVC habitat",
        "chart_notes": "Screenshot shows Folkners Branch converging with the main channel near Farrington Road.",
        "source_confidence": "Moderate - named landmark aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Nearby bridge traffic, constricted water, wakes and submerged hazards.",
        "crappie": 0.94, "largemouth_bass": 0.86, "catfish": 0.84, "bluegill": 0.50,
    },
    {
        "name": "White Oak Creek Channel Edge", "latitude": 35.7480, "longitude": -79.0265,
        "depth_ft": 34, "depth_min_ft": 26, "depth_max_ft": 42,
        "structure": "channel", "exposure_deg": 250, "wind_exposure": "Open W-SW basin",
        "best_species": "Catfish, crappie, largemouth bass",
        "habitat": "Steep 26-42 ft channel edge beside 6-14 ft shelves and a causeway crossing",
        "chart_notes": "Screenshot shows tightly stacked contours and a deep White Oak channel turn.",
        "source_confidence": "Moderate - named landmark aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Deep open water, causeway traffic, no-wake transition and strong boat wakes.",
        "crappie": 0.91, "largemouth_bass": 0.77, "catfish": 0.96, "bluegill": 0.38,
    },
    {
        "name": "Windfall Branch Inside Break", "latitude": 35.7205, "longitude": -79.0580,
        "depth_ft": 27, "depth_min_ft": 20, "depth_max_ft": 34,
        "structure": "channel", "exposure_deg": 115, "wind_exposure": "Protected branch, exposed mouth",
        "best_species": "Crappie, catfish, largemouth bass",
        "habitat": "20-30 ft inside break, branch channel and artificial habitat near deeper water",
        "chart_notes": "Screenshot shows a defined branch channel dropping into the deep main-lake basin.",
        "source_confidence": "Low-moderate - named landmark aligned, GPS approximate",
        "kayak_risk": "Moderate",
        "safety_notes": "Sheltered inside the branch; open-water chop increases rapidly near the mouth.",
        "crappie": 0.92, "largemouth_bass": 0.80, "catfish": 0.89, "bluegill": 0.45,
    },
    {
        "name": "Parkers Creek Submerged Roadbed", "latitude": 35.7160, "longitude": -79.0570,
        "depth_ft": 42, "depth_min_ft": 32, "depth_max_ft": 50,
        "structure": "roadbed", "exposure_deg": 300, "wind_exposure": "Open NW-W basin",
        "best_species": "Catfish, crappie, largemouth bass",
        "habitat": "Submerged roadbed, 32-50 ft channel crossing, points and nearby PVC habitat",
        "chart_notes": "Screenshots show a hard linear crossing and abrupt contour changes near Parkers Creek.",
        "source_confidence": "Low-moderate - named region aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Deep open water and marked submerged hazards; not suitable for casual navigation.",
        "crappie": 0.86, "largemouth_bass": 0.70, "catfish": 0.98, "bluegill": 0.28,
    },
    {
        "name": "Little Beaver Creek PVC Line", "latitude": 35.7045, "longitude": -78.9980,
        "depth_ft": 12, "depth_min_ft": 4, "depth_max_ft": 22,
        "structure": "timber", "exposure_deg": 85, "wind_exposure": "Sheltered creek arm",
        "best_species": "Crappie, largemouth bass, bluegill",
        "habitat": "Long 4-22 ft creek arm with multiple PVC habitat sites and channel swings",
        "chart_notes": "Screenshots show several artificial habitat markers along Little Beaver Creek.",
        "source_confidence": "Moderate - named creek aligned, GPS approximate",
        "kayak_risk": "Low",
        "safety_notes": "Generally protected; watch shallow hazards, standing cover and narrow passages.",
        "crappie": 0.97, "largemouth_bass": 0.88, "catfish": 0.63, "bluegill": 0.84,
    },
    {
        "name": "Ebenezer Mouth Basin Break", "latitude": 35.7100, "longitude": -79.0420,
        "depth_ft": 38, "depth_min_ft": 28, "depth_max_ft": 50,
        "structure": "channel", "exposure_deg": 285, "wind_exposure": "Open W-NW main lake",
        "best_species": "Catfish, crappie, largemouth bass",
        "habitat": "Cove-mouth break from 8-22 ft cover into a 36-50 ft main-lake basin",
        "chart_notes": "Screenshots show a steep basin wall immediately outside the Ebenezer no-wake arm.",
        "source_confidence": "Moderate - named access aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Open-water exposure, abrupt depth change and heavy traffic outside the no-wake area.",
        "crappie": 0.88, "largemouth_bass": 0.78, "catfish": 0.97, "bluegill": 0.34,
    },
    {
        "name": "New Hope River Deep Ledge", "latitude": 35.6680, "longitude": -79.0430,
        "depth_ft": 50, "depth_min_ft": 36, "depth_max_ft": 64,
        "structure": "channel", "exposure_deg": 185, "wind_exposure": "Open main-river fetch",
        "best_species": "Catfish, crappie",
        "habitat": "Deep 36-64 ft river ledge, sharp channel bends, adjacent shelves and PVC habitat",
        "chart_notes": "Screenshots show the deepest channel structure, sharp walls and multiple marked hazards.",
        "source_confidence": "Low-moderate - river reach aligned, GPS approximate",
        "kayak_risk": "High",
        "safety_notes": "Deep exposed water, current, submerged hazards and long distance from protected shoreline.",
        "crappie": 0.80, "largemouth_bass": 0.52, "catfish": 1.00, "bluegill": 0.20,
    },
]

FALLS_LAKE_SAMPLE_SPOTS = [
    {
        "name": "Highway 50 Bridge Channel", "latitude": 36.0240, "longitude": -78.6940,
        "depth_ft": 22, "depth_min_ft": 12, "depth_max_ft": 34,
        "structure": "bridge", "exposure_deg": 180, "wind_exposure": "Wind funnels N-S",
        "best_species": "Crappie, catfish, largemouth bass",
        "habitat": "Bridge pilings, riprap and creek-channel constriction",
        "kayak_risk": "High",
        "safety_notes": "Boat traffic, wakes and constricted water around bridge structure.",
        "crappie": 0.94, "largemouth_bass": 0.80, "catfish": 0.90, "bluegill": 0.45,
    },
    {
        "name": "Rolling View Main Point", "latitude": 36.0030, "longitude": -78.7280,
        "depth_ft": 14, "depth_min_ft": 6, "depth_max_ft": 24,
        "structure": "point", "exposure_deg": 95, "wind_exposure": "Open E-SE fetch",
        "best_species": "Largemouth bass, crappie",
        "habitat": "Main-lake point with secondary drops and scattered rock",
        "kayak_risk": "Moderate",
        "safety_notes": "Open water and marina or recreation traffic can produce wakes.",
        "crappie": 0.78, "largemouth_bass": 0.93, "catfish": 0.65, "bluegill": 0.65,
    },
    {
        "name": "Beaverdam Protected Cove", "latitude": 36.0430, "longitude": -78.6970,
        "depth_ft": 7, "depth_min_ft": 2, "depth_max_ft": 13,
        "structure": "cove", "exposure_deg": 60, "wind_exposure": "Sheltered from W-SW wind",
        "best_species": "Bluegill, largemouth bass, crappie",
        "habitat": "Protected shoreline, shallow cover and secondary points",
        "kayak_risk": "Low",
        "safety_notes": "Generally sheltered; watch recreation traffic near access areas.",
        "crappie": 0.76, "largemouth_bass": 0.90, "catfish": 0.48, "bluegill": 0.95,
    },
    {
        "name": "Ledge Rock Channel Edge", "latitude": 36.0550, "longitude": -78.7350,
        "depth_ft": 18, "depth_min_ft": 8, "depth_max_ft": 30,
        "structure": "channel", "exposure_deg": 225, "wind_exposure": "Moderate SW fetch",
        "best_species": "Crappie, largemouth bass, catfish",
        "habitat": "Creek-channel edge, rock and nearby standing or submerged wood",
        "kayak_risk": "Moderate",
        "safety_notes": "Open reaches can build chop; watch submerged timber and boat wakes.",
        "crappie": 0.91, "largemouth_bass": 0.86, "catfish": 0.82, "bluegill": 0.55,
    },
    {
        "name": "Sandling Beach Pocket", "latitude": 36.0380, "longitude": -78.6800,
        "depth_ft": 8, "depth_min_ft": 3, "depth_max_ft": 15,
        "structure": "cove", "exposure_deg": 315, "wind_exposure": "Protected except N-NW wind",
        "best_species": "Bluegill, largemouth bass, crappie",
        "habitat": "Protected pocket, shallow flats and shoreline cover",
        "kayak_risk": "Low",
        "safety_notes": "Stay clear of designated swimming and high-use recreation areas.",
        "crappie": 0.78, "largemouth_bass": 0.88, "catfish": 0.45, "bluegill": 0.94,
    },
]

HARRIS_LAKE_SAMPLE_SPOTS = [
    {
        "name": "Harris Lake County Park Point", "latitude": 35.6260, "longitude": -78.9120,
        "depth_ft": 12, "depth_min_ft": 4, "depth_max_ft": 22,
        "structure": "point", "exposure_deg": 225, "wind_exposure": "Moderate SW fetch",
        "best_species": "Largemouth bass, crappie, bluegill",
        "habitat": "Park-side point, shallow cover and access to deeper reservoir water",
        "kayak_risk": "Moderate",
        "safety_notes": "Watch recreation traffic and open-water chop outside protected shoreline.",
        "crappie": 0.78, "largemouth_bass": 0.94, "catfish": 0.62, "bluegill": 0.80,
    },
    {
        "name": "Buckhorn Creek Channel Edge", "latitude": 35.6050, "longitude": -78.9450,
        "depth_ft": 20, "depth_min_ft": 10, "depth_max_ft": 32,
        "structure": "channel", "exposure_deg": 160, "wind_exposure": "Moderate S-SE fetch",
        "best_species": "Crappie, catfish, largemouth bass",
        "habitat": "Creek-channel edge, submerged timber and adjacent points",
        "kayak_risk": "Moderate",
        "safety_notes": "Watch submerged timber, changing water level and open-water boat wakes.",
        "crappie": 0.91, "largemouth_bass": 0.85, "catfish": 0.86, "bluegill": 0.52,
    },
    {
        "name": "Avent Ferry Protected Arm", "latitude": 35.6410, "longitude": -78.9360,
        "depth_ft": 9, "depth_min_ft": 3, "depth_max_ft": 18,
        "structure": "cove", "exposure_deg": 45, "wind_exposure": "Protected except NE wind",
        "best_species": "Largemouth bass, bluegill, crappie",
        "habitat": "Protected arm, shallow wood, secondary points and spawning cover",
        "kayak_risk": "Low",
        "safety_notes": "Generally sheltered; stay alert near access traffic and submerged cover.",
        "crappie": 0.76, "largemouth_bass": 0.95, "catfish": 0.48, "bluegill": 0.90,
    },
    {
        "name": "NC-42 Southern Channel", "latitude": 35.5780, "longitude": -78.9440,
        "depth_ft": 24, "depth_min_ft": 12, "depth_max_ft": 38,
        "structure": "channel", "exposure_deg": 15, "wind_exposure": "Open N-NE fetch",
        "best_species": "Catfish, crappie, largemouth bass",
        "habitat": "Southern channel bend, road-access area and nearby flats",
        "kayak_risk": "High",
        "safety_notes": "Open water, ramp traffic and long fetch can produce steep chop.",
        "crappie": 0.86, "largemouth_bass": 0.78, "catfish": 0.94, "bluegill": 0.42,
    },
    {
        "name": "Cary Branch Timber Pocket", "latitude": 35.6330, "longitude": -78.9660,
        "depth_ft": 11, "depth_min_ft": 4, "depth_max_ft": 21,
        "structure": "timber", "exposure_deg": 105, "wind_exposure": "Sheltered western pocket",
        "best_species": "Largemouth bass, crappie, bluegill",
        "habitat": "Creek pocket, standing or submerged timber and nearby channel access",
        "kayak_risk": "Low",
        "safety_notes": "Protected water but submerged timber can obstruct travel and landing.",
        "crappie": 0.90, "largemouth_bass": 0.93, "catfish": 0.64, "bluegill": 0.82,
    },
]


def sample_zones(lake_name: str = "Jordan Lake") -> gpd.GeoDataFrame:
    """Return built-in representative fishing zones for a supported lake."""
    if lake_name == "Falls Lake":
        spots = FALLS_LAKE_SAMPLE_SPOTS
    elif lake_name == "Harris Lake":
        spots = HARRIS_LAKE_SAMPLE_SPOTS
    else:
        spots = SAMPLE_SPOTS
    frame = pd.DataFrame(spots)
    if "chart_notes" not in frame:
        frame["chart_notes"] = "No screenshot analysis supplied for this lake."
    if "source_confidence" not in frame:
        frame["source_confidence"] = "Not screenshot-derived"
    geometry = [Point(lon, lat) for lat, lon in zip(frame["latitude"], frame["longitude"])]
    return gpd.GeoDataFrame(frame, geometry=geometry, crs="EPSG:4326")


def load_zones(
    path_value: str | None = None,
    lake_name: str = "Jordan Lake",
) -> tuple[gpd.GeoDataFrame, str]:
    """Load local GeoJSON/shapefile data or return the built-in sample zones."""
    if not path_value:
        return sample_zones(lake_name), f"Built-in {lake_name} fishing zones"

    path = Path(path_value).expanduser()
    if not path.exists():
        return sample_zones(lake_name), f"File not found; using sample spots: {path}"

    try:
        zones = gpd.read_file(path)
        if zones.empty:
            raise ValueError("geospatial file contains no features")
        zones = zones.to_crs(epsg=4326) if zones.crs else zones.set_crs(epsg=4326)
        points = zones.geometry.representative_point()

        normalized = gpd.GeoDataFrame(geometry=zones.geometry, crs=zones.crs)
        normalized["name"] = _first_column(zones, ["name", "spot_name", "zone"], "Lake zone")
        normalized["depth_ft"] = pd.to_numeric(
            _first_column(zones, ["depth_ft", "depth", "contour", "elevation"], 10),
            errors="coerce",
        ).fillna(10)
        normalized["depth_min_ft"] = pd.to_numeric(
            _first_column(zones, ["depth_min_ft", "min_depth_ft", "depth_min"], float("nan")),
            errors="coerce",
        ).fillna(normalized["depth_ft"])
        normalized["depth_max_ft"] = pd.to_numeric(
            _first_column(zones, ["depth_max_ft", "max_depth_ft", "depth_max"], float("nan")),
            errors="coerce",
        ).fillna(normalized["depth_ft"])
        normalized["structure"] = _first_column(
            zones, ["structure", "habitat", "type"], "channel"
        ).astype(str)
        normalized["exposure_deg"] = pd.to_numeric(
            _first_column(zones, ["exposure_deg", "bearing", "aspect"], 180),
            errors="coerce",
        ).fillna(180)
        normalized["wind_exposure"] = _first_column(
            zones, ["wind_exposure", "exposure", "wind_notes"], "Exposure not supplied"
        ).astype(str)
        normalized["best_species"] = _first_column(
            zones, ["best_species", "species", "target_species"], "Not specified"
        ).astype(str)
        normalized["habitat"] = _first_column(
            zones, ["habitat", "description", "cover"], "No habitat details supplied"
        ).astype(str)
        normalized["kayak_risk"] = _first_column(
            zones, ["kayak_risk", "risk", "safety_level"], "Unknown"
        ).astype(str)
        normalized["safety_notes"] = _first_column(
            zones, ["safety_notes", "safety", "notes"], "Assess conditions before launching."
        ).astype(str)
        normalized["chart_notes"] = _first_column(
            zones, ["chart_notes", "source_notes"], "No screenshot analysis supplied."
        ).astype(str)
        normalized["source_confidence"] = _first_column(
            zones, ["source_confidence", "confidence"], "Unknown"
        ).astype(str)
        for species in ("crappie", "largemouth_bass", "catfish", "bluegill"):
            normalized[species] = pd.to_numeric(
                _first_column(zones, [species, f"{species}_suitability"], 0.65),
                errors="coerce",
            ).fillna(0.65).clip(0, 1)
        normalized["latitude"] = points.y
        normalized["longitude"] = points.x
        return normalized, f"Loaded {len(normalized)} zones from {path.name}"
    except Exception as exc:
        return sample_zones(lake_name), f"Could not load file; using sample spots: {exc}"


def _first_column(frame: gpd.GeoDataFrame, candidates: list[str], default):
    for column in candidates:
        if column in frame.columns:
            return frame[column]
    return pd.Series([default] * len(frame), index=frame.index)


def build_map(
    zones: pd.DataFrame,
    contours: gpd.GeoDataFrame | None = None,
    show_usgs_topographic_contours: bool = False,
) -> folium.Map:
    """Create an interactive score map."""
    center = [zones["latitude"].mean(), zones["longitude"].mean()]
    lake_map = folium.Map(location=center, zoom_start=11, tiles="CartoDB positron")

    if show_usgs_topographic_contours:
        folium.WmsTileLayer(
            url=(
                "https://carto.nationalmap.gov/arcgis/services/"
                "contours/MapServer/WMSServer"
            ),
            layers="0,9,14,19",
            fmt="image/png",
            transparent=True,
            name="USGS topographic contours (not bathymetry)",
            overlay=True,
            control=True,
            attr="USGS The National Map - topographic elevation contours",
        ).add_to(lake_map)

    if contours is not None and not contours.empty:
        contour_group = folium.FeatureGroup(name="Imported depth contours", show=True)
        contour_json = contours[["depth_ft", "source_field", "geometry"]].to_json()
        folium.GeoJson(
            contour_json,
            style_function=_contour_style,
            highlight_function=lambda feature: {"weight": 5, "opacity": 1.0},
            tooltip=GeoJsonTooltip(
                fields=["depth_ft", "source_field"],
                aliases=["Depth (ft)", "Source field"],
                localize=True,
                sticky=False,
            ),
            smooth_factor=1.5,
        ).add_to(contour_group)
        _add_contour_labels(contour_group, contours)
        contour_group.add_to(lake_map)

    for _, zone in zones.iterrows():
        score = int(zone["score"])
        color = "#238b45" if score >= 75 else "#f0a202" if score >= 55 else "#d73027"
        popup = folium.Popup(
            (
                f"<b>#{int(zone['rank'])} {zone['name']}</b><br>"
                f"Score: {score}/100<br>"
                f"Catch-history adjustment: {zone['history_adjustment']:+.1f}<br>"
                f"Depth range: {zone['depth_min_ft']:.0f}-{zone['depth_max_ft']:.0f} ft<br>"
                f"Structure: {zone['structure']}<br>"
                f"Wind exposure: {zone['wind_exposure']}<br>"
                f"Best species: {zone['best_species']}<br>"
                f"Species suitability: {zone['species_suitability_pct']:.0f}%<br>"
                f"Kayak risk: <b>{zone['kayak_risk']}</b><br>"
                f"{zone['habitat']}<br><br>{zone['reason']}<br><br>"
                f"<b>Chart analysis:</b> {zone['chart_notes']}<br>"
                f"<b>Confidence:</b> {zone['source_confidence']}<br><br>"
                f"<b>Safety:</b> {zone['safety_notes']}"
            ),
            max_width=360,
        )
        folium.CircleMarker(
            location=[zone["latitude"], zone["longitude"]],
            radius=7 + score / 14,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.78,
            weight=2,
            tooltip=f"#{int(zone['rank'])} {zone['name']}: {score}",
            popup=popup,
        ).add_to(lake_map)

    folium.LayerControl().add_to(lake_map)
    return lake_map


def _contour_style(feature: dict) -> dict:
    depth = float(feature.get("properties", {}).get("depth_ft", 0))
    if depth < 5:
        color = "#9ecae1"
    elif depth < 10:
        color = "#4292c6"
    elif depth < 20:
        color = "#2171b5"
    elif depth < 30:
        color = "#08519c"
    else:
        color = "#08306b"
    geometry_type = feature.get("geometry", {}).get("type", "")
    return {
        "color": color,
        "weight": 2.5,
        "opacity": 0.85,
        "fillColor": color,
        "fillOpacity": 0.18 if "Polygon" in geometry_type else 0,
    }


def _add_contour_labels(
    contour_group: folium.FeatureGroup,
    contours: gpd.GeoDataFrame,
    max_labels: int = 150,
) -> None:
    """Add compact depth labels at representative points on contour features."""
    if len(contours) > max_labels:
        step = max(1, len(contours) // max_labels)
        label_rows = contours.iloc[::step].head(max_labels)
    else:
        label_rows = contours

    for _, contour in label_rows.iterrows():
        point = contour.geometry.representative_point()
        depth = float(contour["depth_ft"])
        folium.Marker(
            location=[point.y, point.x],
            icon=folium.DivIcon(
                icon_size=(48, 16),
                icon_anchor=(24, 8),
                html=(
                    '<div style="font-size:10px;font-weight:600;color:#08306b;'
                    'text-shadow:-1px -1px 0 white,1px -1px 0 white,'
                    '-1px 1px 0 white,1px 1px 0 white;white-space:nowrap;'
                    f'text-align:center;">{depth:g} ft</div>'
                ),
            ),
            interactive=False,
        ).add_to(contour_group)
