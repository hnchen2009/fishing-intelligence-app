# Fishing Intelligence

A Streamlit prototype that ranks fishing zones on supported North Carolina
lakes using target-species behavior, public weather and water data, depth,
structure, and wind exposure. It also recommends lure type, size, color, and
retrieve speed.

## Features

- Species profiles for crappie, largemouth bass, catfish, and bluegill
- Daily Open-Meteo forecast data
- Scores and ranks lake zones from 0 to 100
- Interactive Folium map and CSV export
- Local GeoJSON or shapefile support
- Automatic depth-contour overlays from configured public vector sources
- Optional USGS National Map topographic contour context
- Built-in representative Jordan, Falls, and Harris Lake zones with habitat and kayak safety notes
- Persistent catch log that learns from species, lure, depth, weather, location, and results
- Automatic lake data loading configured in `data_sources.py`

## Setup

```powershell
cd C:\Users\CHN\fishing-intelligence-app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

## Fishing-zone data

Enter a local `.geojson` or `.shp` zone path in the sidebar. Geometry may be points,
lines, or polygons; non-point features are represented on the map by an
interior representative point.

The loader recognizes these optional attributes:

| App field | Accepted source fields | Default |
| --- | --- | --- |
| Name | `name`, `spot_name`, `zone` | Lake zone |
| Depth in feet | `depth_ft`, `depth`, `contour`, `elevation` | 10 |
| Minimum depth | `depth_min_ft`, `min_depth_ft`, `depth_min` | Scoring depth |
| Maximum depth | `depth_max_ft`, `max_depth_ft`, `depth_max` | Scoring depth |
| Structure | `structure`, `habitat`, `type` | channel |
| Wind exposure | `exposure_deg`, `bearing`, `aspect` | 180 |
| Wind description | `wind_exposure`, `exposure`, `wind_notes` | Not supplied |
| Best species | `best_species`, `species`, `target_species` | Not specified |
| Habitat detail | `habitat`, `description`, `cover` | No details supplied |
| Kayak risk | `kayak_risk`, `risk`, `safety_level` | Unknown |
| Safety notes | `safety_notes`, `safety`, `notes` | Generic warning |

Species suitability can be supplied as a value from 0 to 1 in `crappie`,
`largemouth_bass`, `catfish`, or `bluegill` columns. The loader also accepts
the same names with a `_suitability` suffix.

For shapefiles, keep the associated `.dbf`, `.shx`, and `.prj` files beside the
`.shp` file.

## Automatic public data

The app loads configured public sources automatically when it starts or when
the selected lake changes:

- Open-Meteo daily forecast data
- Nearby USGS instantaneous water temperature (`00010`) and lake level or gage
  height (`62614` or `00065`) when an active station is available
- A verified public bathymetric vector URL when configured

Responses are cached with `st.cache_data`. Network errors, empty USGS results,
and unavailable contour sources are shown in the sidebar and do not stop the
app. When no verified bathymetric source is configured, the map displays
fishing zones without contours.

Lake source definitions are in `LAKE_SOURCES` in `data_sources.py`. To add a
verified contour source later, set `contour_url` to a public GeoJSON URL, ZIP
shapefile URL, ArcGIS FeatureServer layer, or queryable MapServer layer. Keep
the URL as `None` until its publisher, coverage, units, datum, and license have
been verified.

## Depth contour data

Contour data is independent from scored fishing zones. Automatic sources may
be public GeoJSON, ZIP shapefiles, ArcGIS `FeatureServer` layers, or queryable
`MapServer` layers configured through `LAKE_SOURCES`.

Common depth fields such as `depth_ft`, `depth`, `depth_m`, and `contour_depth`
are detected automatically. Common bottom-elevation fields such as `elevation`,
`elev`, `contour`, and their feet/meter variants are also recognized. For
bottom elevations, the app calculates:

```text
depth = configured pool elevation - bottom elevation
```

Bottom-elevation conversion uses the pool elevation configured for each lake,
but actual lake levels change. Units are inferred from field names ending in
`_m` or containing `meter`; ambiguous fields default to feet. A missing CRS is
assumed to be WGS84. ArcGIS service queries are spatially limited to the
selected lake area.

No verified public contour URL is currently configured for Jordan Lake or
Falls Lake. Until one is verified, both lakes use fishing-zone data only.
Jordan Lake includes an external link to the i-Boating viewer for users who
want to inspect its proprietary depth chart directly. Its chart content is not
downloaded, scraped, cached, or redistributed by this app.

Jordan and Harris Lake both have uploaded Lowrance AT5 chart packages under
`map_screenshots`. AT5 is a final device-chart format and cannot be read by
GeoPandas. If either source is exported to GeoJSON or a shapefile and placed
in its configured directory, the app will load it automatically. Until then,
both lakes use their fallback fishing zones.

## Scoring model

The prototype combines preferred species depth, habitat structure, local
species suitability, wind alignment, temperature, cloud cover, pressure,
precipitation, and humidity.
Scores are heuristic and intended as decision support, not biological or
navigation-grade predictions.

## Catch log page

Use the **Catch Log** page in Streamlit's page navigation. Catch entries are
stored locally in `catch_log.csv`. Fields include date/time, lake,
species, spot name, GPS coordinates, fishing depth, lure type and color,
weather, wind, caught-fish status, number caught, and notes.

For future rankings, prior entries are weighted by similarity in species,
lake, location, depth, temperature, wind speed and direction, humidity,
pressure, cloud cover, and precipitation. Successful matching catches increase
future scores. Catch history can adjust a spot by at most 8 points, and
confidence grows gradually with additional matching entries. This prevents one
trip from dominating the baseline habitat and weather model.

Lure history is grouped by lure type, size, color, and retrieve speed. A
historical lure replaces the rule-based recommendation only when matching logs
contain at least two relevant entries and enough positive evidence. The
recommendation displays a confidence score, its source, and supporting sample
count.

## Built-in zone data

The bundled zones represent Farrington Point, Farrington Road bridge, New Hope
Creek, the US-64 causeway, Ebenezer Church, Robeson Creek, and protected coves.
Coordinates are based on public access and geographic references, but fishing
coordinates, depth, habitat, exposure, suitability, and kayak risk are
representative planning estimates. They are not surveyed contour data.

Jordan Lake zone depth ranges and structure notes were refined from user
supplied chart screenshots. The app records a chart-analysis note and source
confidence for each zone. Screenshot-derived values are approximate and must
not be used for navigation.

The scored Jordan Lake dataset also includes screenshot-derived zones for
Folkners Branch, White Oak Creek, Windfall Branch, the Parkers Creek submerged
roadbed, Little Beaver Creek PVC habitat, the Ebenezer basin break, and the
deep New Hope River ledge.

## Disclaimer

This app is not for navigation and does not guarantee fishing success.
Conditions can change quickly. Wear a PFD, follow local regulations, and use
official navigation charts.
