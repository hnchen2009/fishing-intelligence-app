"""Streamlit fishing intelligence application for supported lakes."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st
from streamlit_folium import st_folium

from catch_log import load_catch_log
from data_sources import LAKE_SOURCES, get_contours, get_usgs_water_data, get_weather
from lures import recommend_lure
from map_view import build_map, load_zones
from scoring import score_zones
from species import SPECIES_PROFILES
from weather import wind_compass

st.set_page_config(page_title="Fishing Intelligence", layout="wide")

st.title("Fishing Intelligence")
st.caption("Automatic public-data fishing spot ranking for supported North Carolina lakes")

with st.sidebar:
    st.header("Trip settings")
    lake_name = st.selectbox("Lake", list(LAKE_SOURCES))
    species = st.selectbox("Target species", list(SPECIES_PROFILES))
    forecast_date = st.date_input(
        "Forecast date",
        value=date.today(),
        min_value=date.today(),
        max_value=date.today() + timedelta(days=15),
    )

zones, data_status = load_zones(lake_name=lake_name)
weather, using_fallback, weather_status = get_weather(lake_name, forecast_date)
water_data, water_status = get_usgs_water_data(lake_name)
contours, contour_status = get_contours(lake_name)
catch_history = load_catch_log()
ranked = score_zones(
    zones,
    weather,
    species,
    catch_log=catch_history,
    lake=lake_name,
)

with st.sidebar:
    st.divider()
    st.header("Public data status")
    if using_fallback:
        st.warning(f"Weather unavailable: {weather_status}")
    else:
        st.success("Weather loaded")
    if water_data is None:
        st.warning(water_status)
    else:
        st.success("USGS water data loaded")
    if contours is None:
        st.info(contour_status)
    else:
        st.success("Contours loaded")
    external_chart_url = LAKE_SOURCES[lake_name].get("external_chart_url")
    if external_chart_url:
        st.link_button("Open i-Boating depth chart", external_chart_url)
        st.caption("External proprietary chart; not imported into this app.")

st.info(data_status)
st.subheader(
    f"{lake_name}: {SPECIES_PROFILES[species]['label']} forecast for {weather['date']}"
)
metrics = st.columns(7)
metric_values = [
    ("Temperature", f"{weather['temperature_f']:.0f} F"),
    ("Wind", f"{weather['wind_speed_mph']:.0f} mph {wind_compass(weather['wind_direction_deg'])}"),
    ("Humidity", f"{weather['humidity_pct']:.0f}%"),
    ("Pressure", f"{weather['pressure_hpa']:.0f} hPa"),
    ("Clouds", f"{weather['cloud_cover_pct']:.0f}%"),
    ("Precipitation", f"{weather['precipitation_in']:.2f} in"),
    ("Top score", f"{ranked.iloc[0]['score']}/100"),
]
for column, (label, value) in zip(metrics, metric_values):
    column.metric(label, value)

if water_data is not None:
    water_columns = st.columns(3)
    water_temperature = water_data.get("water_temperature_f")
    water_level = water_data.get("water_level_ft")
    water_columns[0].metric(
        "USGS water temperature",
        f"{water_temperature:.1f} F" if water_temperature is not None else "Unavailable",
    )
    water_columns[1].metric(
        water_data.get("water_level_type") or "USGS water level",
        f"{water_level:.2f} ft" if water_level is not None else "Unavailable",
    )
    water_columns[2].metric("USGS station", water_data.get("station_number") or "Unknown")
    st.caption(
        f"{water_data.get('station_name', 'USGS station')} | "
        f"Latest observation: {water_data.get('observed_at') or 'time unavailable'} | "
        "USGS real-time values are provisional."
    )

map_column, ranking_column = st.columns([1.65, 1])
with map_column:
    st.subheader("Ranked spot map")
    st_folium(
        build_map(
            ranked,
            contours=contours,
            show_usgs_topographic_contours=False,
        ),
        use_container_width=True,
        height=610,
    )

with ranking_column:
    st.subheader("Spot rankings")
    display_columns = [
        "rank",
        "name",
        "score",
        "history_adjustment",
        "species_suitability_pct",
        "depth_min_ft",
        "depth_max_ft",
        "structure",
        "best_species",
        "source_confidence",
        "kayak_risk",
    ]
    st.dataframe(
        ranked[display_columns],
        hide_index=True,
        use_container_width=True,
        height=420,
        column_config={
            "rank": st.column_config.NumberColumn("Rank", format="#%d"),
            "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100),
            "history_adjustment": st.column_config.NumberColumn(
                "History", format="%+.1f"
            ),
            "species_suitability_pct": st.column_config.ProgressColumn(
                "Species fit", min_value=0, max_value=100, format="%d%%"
            ),
            "depth_min_ft": st.column_config.NumberColumn("Min depth", format="%.0f ft"),
            "depth_max_ft": st.column_config.NumberColumn("Max depth", format="%.0f ft"),
            "best_species": "Best species",
            "source_confidence": "Source confidence",
            "kayak_risk": "Kayak risk",
        },
    )

    top_zone = ranked.iloc[0].to_dict()
    lure = recommend_lure(
        species,
        weather,
        top_zone,
        catch_log=catch_history,
        lake=lake_name,
    )
    st.subheader(f"Lure recommendation: {top_zone['name']}")
    st.metric("Lure confidence", f"{lure['score']}/100")
    st.write(f"**Type:** {lure['type']}")
    st.write(f"**Size:** {lure['size']}")
    st.write(f"**Color:** {lure['color']}")
    st.write(f"**Retrieve:** {lure['retrieve']}")
    st.caption(lure["source"])
    st.write(f"**Habitat:** {top_zone['habitat']}")
    st.write(
        f"**Depth range:** {top_zone['depth_min_ft']:.0f}-{top_zone['depth_max_ft']:.0f} ft"
    )
    st.write(f"**Wind exposure:** {top_zone['wind_exposure']}")
    st.write(f"**Best species:** {top_zone['best_species']}")
    st.write(f"**Chart analysis:** {top_zone['chart_notes']}")
    st.caption(f"Source confidence: {top_zone['source_confidence']}")
    risk_label = str(top_zone["kayak_risk"]).lower()
    risk_message = f"Kayak risk: {top_zone['kayak_risk']}. {top_zone['safety_notes']}"
    if risk_label == "high":
        st.error(risk_message)
    elif risk_label == "moderate":
        st.warning(risk_message)
    else:
        st.info(risk_message)

export_columns = [
    "rank",
    "name",
    "score",
    "history_adjustment",
    "history_samples",
    "species_suitability_pct",
    "latitude",
    "longitude",
    "depth_ft",
    "depth_min_ft",
    "depth_max_ft",
    "structure",
    "habitat",
    "exposure_deg",
    "wind_exposure",
    "best_species",
    "kayak_risk",
    "safety_notes",
    "chart_notes",
    "source_confidence",
    "reason",
]
csv_data = ranked[export_columns].to_csv(index=False).encode("utf-8")
st.download_button(
    "Export ranked spots to CSV",
    data=csv_data,
    file_name=(
        f"{lake_name.lower().replace(' ', '_')}_"
        f"{species.replace(' ', '_')}_{weather['date']}.csv"
    ),
    mime="text/csv",
)

st.divider()
st.caption(
    "Disclaimer: This app is not for navigation and does not guarantee fishing success. "
    "Sample coordinates, depths, and safety ratings are planning estimates, not surveyed data. "
    "Conditions can change quickly. Wear a PFD, follow local regulations, and use official charts."
)
