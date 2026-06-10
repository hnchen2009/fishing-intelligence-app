"""Open-Meteo weather client with a deterministic offline fallback."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import requests

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

DEMO_WEATHER = {
    "date": date.today().isoformat(),
    "temperature_f": 72.0,
    "humidity_pct": 64.0,
    "pressure_hpa": 1014.0,
    "cloud_cover_pct": 45.0,
    "precipitation_in": 0.0,
    "wind_speed_mph": 7.0,
    "wind_direction_deg": 225.0,
}


def _mean_for_day(hourly: dict, field: str, day: str) -> float:
    frame = pd.DataFrame({"time": hourly.get("time", []), field: hourly.get(field, [])})
    if frame.empty:
        return float("nan")
    frame["time"] = pd.to_datetime(frame["time"])
    values = frame.loc[frame["time"].dt.strftime("%Y-%m-%d") == day, field]
    return float(pd.to_numeric(values, errors="coerce").mean())


def fetch_daily_weather(
    latitude: float,
    longitude: float,
    forecast_date: date,
    timeout: int = 12,
) -> tuple[dict, bool, str]:
    """Fetch one forecast day. Returns weather, fallback flag, and status message."""
    target = forecast_date.isoformat()
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": ",".join(
            [
                "temperature_2m_mean",
                "precipitation_sum",
                "wind_speed_10m_max",
                "wind_direction_10m_dominant",
                "cloud_cover_mean",
            ]
        ),
        "hourly": "relative_humidity_2m,pressure_msl",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "America/New_York",
        "start_date": target,
        "end_date": target,
    }

    try:
        response = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        daily = payload["daily"]
        if not daily.get("time"):
            raise ValueError("Open-Meteo returned no daily forecast")

        weather = {
            "date": daily["time"][0],
            "temperature_f": float(daily["temperature_2m_mean"][0]),
            "humidity_pct": _mean_for_day(payload["hourly"], "relative_humidity_2m", target),
            "pressure_hpa": _mean_for_day(payload["hourly"], "pressure_msl", target),
            "cloud_cover_pct": float(daily["cloud_cover_mean"][0]),
            "precipitation_in": float(daily["precipitation_sum"][0]),
            "wind_speed_mph": float(daily["wind_speed_10m_max"][0]),
            "wind_direction_deg": float(daily["wind_direction_10m_dominant"][0]),
        }
        if any(not np.isfinite(value) for key, value in weather.items() if key != "date"):
            raise ValueError("Open-Meteo returned incomplete weather values")
        return weather, False, "Live forecast from Open-Meteo"
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        fallback = DEMO_WEATHER.copy()
        fallback["date"] = target
        return fallback, True, f"Demo weather in use: {exc}"


def wind_compass(degrees: float) -> str:
    """Convert meteorological degrees to a 16-point compass direction."""
    labels = [
        "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
        "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
    ]
    return labels[int((degrees % 360) / 22.5 + 0.5) % 16]

