"""
External API Services
=====================
Centralized service for fetching data from external, non-agentic providers.
"""

from __future__ import annotations

import logging
import httpx
from typing import Any

from backend.core.config import settings

logger = logging.getLogger(__name__)

async def get_weather_data(lat: float, lon: float) -> dict[str, Any]:
    """
    Fetches real-time weather data from Open-Meteo for the given coordinates.
    
    Query Parameters:
      - current=temperature_2m,precipitation,wind_speed_10m
    
    Returns:
      {
        "temperature": float,
        "precipitation": float,
        "wind_speed": float
      }
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,precipitation,wind_speed_10m"
    }
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(settings.OPENMETEO_API_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            current = data.get("current", {})
            return {
                "temperature": current.get("temperature_2m"),
                "precipitation": current.get("precipitation"),
                "wind_speed": current.get("wind_speed_10m")
            }
            
    except Exception as e:
        logger.error(f"Failed to fetch weather data from Open-Meteo: {e}")
        # Return Nones so the Skeptic agent can handle the missing data gracefully
        return {
            "temperature": None,
            "precipitation": None,
            "wind_speed": None
        }
