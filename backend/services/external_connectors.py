"""
External API Connectors Hub
===========================
This module provides a centralized approach for fetching data from external APIs
(e.g., Google Maps Traffic, Weather APIs, Social Media Feeds) and ingesting
them into the CIRO Agentic Pipeline.

By normalizing external data into the `SignalCreate` schema, we guarantee
zero schema mismatches in the database (`SignalStaging`). The IngestorAgent
(using Gemini) handles the unstructured-to-structured parsing automatically.
"""

import logging
import httpx
import os
from datetime import datetime
from typing import Any, Callable

from backend.schemas.pydantic_models import SignalCreate, GeoPoint

logger = logging.getLogger(__name__)

# A registry of external API connector functions
# Each function should fetch data and yield/return a list of `SignalCreate` payloads.
_CONNECTORS: list[Callable[[], list[SignalCreate]]] = []

def register_connector(func: Callable[[], list[SignalCreate]]) -> Callable:
    """Decorator to register a new external API fetcher."""
    _CONNECTORS.append(func)
    return func


@register_connector
async def fetch_weather_api() -> list[SignalCreate]:
    """
    Example: Fetching from an external Weather API (e.g., OpenWeatherMap).
    """
    api_key = os.getenv("OPENWEATHER_API_KEY")
    logger.info(f"Fetching from External Weather API using key: {api_key[:4]}***" if api_key else "No Weather API key found.")
    
    # In reality: 
    # async with httpx.AsyncClient() as client:
    #     res = await client.get(f"https://api.openweathermap.org/data/2.5/alerts?appid={api_key}")
    #     data = res.json()
    
    # Mock response
    mock_api_data = {
        "event": "Severe Thunderstorm Warning",
        "description": "60 mph wind gusts and quarter size hail.",
        "lat": 33.749,
        "lon": -84.388
    }
    
    # Normalize into the universal CIRO Signal schema
    signal = SignalCreate(
        source_type="WEATHER_API",
        raw_data=mock_api_data,
        location=GeoPoint(lat=mock_api_data["lat"], lon=mock_api_data["lon"]),
        received_at=datetime.utcnow()
    )
    return [signal]


@register_connector
async def fetch_google_maps_traffic() -> list[SignalCreate]:
    """
    Example: Fetching from Google Maps / Waze API for road blockages or accidents.
    """
    api_key = os.getenv("GOOGLE_MAPS_API_KEY")
    logger.info(f"Fetching from Google Maps Traffic API using key: {api_key[:4]}***" if api_key else "No Google Maps API key found.")
    
    # Fetch logic here...
    mock_traffic_data = {
        "incident_type": "Accident",
        "severity": "Major",
        "street": "I-85 North",
        "coordinates": {"lat": 33.755, "lng": -84.390}
    }
    
    signal = SignalCreate(
        source_type="TRAFFIC_API",
        raw_data=mock_traffic_data,
        location=GeoPoint(lat=mock_traffic_data["coordinates"]["lat"], lon=mock_traffic_data["coordinates"]["lng"]),
        received_at=datetime.utcnow()
    )
    return [signal]


async def run_all_connectors(ingest_callback: Callable[[SignalCreate], Any]):
    """
    Executes all registered external API connectors.
    This can be hooked up to a cron job, Celery worker, or APScheduler.
    
    Args:
        ingest_callback: The function to call to insert the signal into the DB
                         (e.g., `api.signals.ingest_signal`).
    """
    logger.info(f"Running {len(_CONNECTORS)} external API connectors...")
    for connector in _CONNECTORS:
        try:
            signals = await connector()
            for sig in signals:
                await ingest_callback(sig)
                logger.debug(f"Ingested external signal from {sig.source_type}")
        except Exception as e:
            logger.error(f"Connector {connector.__name__} failed: {e}")

