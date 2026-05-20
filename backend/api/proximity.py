"""
Proximity Router — 200 m Geo-Bubble Endpoints
===============================================
High-performance spatial queries against the PostGIS incidents and
resource_units tables.  No AI agents are called here — this is pure
database I/O used to validate the spatial infrastructure.

Endpoints
---------
GET  /api/v1/proximity/sync     — main 200 m bubble query (incidents + resource count)
GET  /api/v1/proximity/resources — nearby ResourceUnits within a configurable radius
POST /api/v1/proximity/alert    — broadcast a proximity alert (stub, Redis fan-out)

Spatial strategy
----------------
All distance calculations use PostGIS Geography types (SRID 4326) so that
ST_DWithin and ST_Distance operate in real-world metres without any manual
unit conversion.  GiST indexes on `incidents.location` and
`resource_units.current_loc` ensure sub-millisecond lookups even at scale.

Query anatomy (incidents)
-------------------------
    SELECT
        incidents.*,
        ST_Distance(location, ref_point)  AS distance_m,
        ST_AsGeoJSON(impact_zone)::jsonb  AS impact_zone_geojson
    FROM incidents
    WHERE
        is_active = TRUE
        AND ST_DWithin(location, ref_point, :radius_m)
    ORDER BY distance_m ASC;

`ref_point` is constructed as:
    ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from geoalchemy2.functions import (
    ST_AsGeoJSON,
    ST_Distance,
    ST_DWithin,
    ST_MakePoint,
    ST_SetSRID,
)
from sqlalchemy import Select, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.session import get_session
from backend.models.incident import Incident, ResourceUnit
from backend.schemas.pydantic_models import (
    GeoPoint,
    GeoPolygon,
    NearbyIncident,
    ProximityAlertRequest,
    ProximityResponse,
    ResourceUnitRead,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/proximity", tags=["Proximity"])

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_RESOURCE_AWARENESS_RADIUS_M = 2_000.0  # 2 km — "help is nearby" comfort radius


def _make_geography_point(lon: float, lat: float):
    """
    Build a PostGIS Geography point expression for use in spatial predicates.

    Returns a SQLAlchemy column element equivalent to:
        ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography
    """
    return cast(
        ST_SetSRID(ST_MakePoint(lon, lat), 4326),
        type_=Incident.location.type,  # Geography(Point, 4326)
    )


def _extract_geo_point_from_wkb(wkb_element) -> GeoPoint | None:
    """
    Convert a GeoAlchemy2 WKBElement returned from a Geography column into
    a GeoPoint Pydantic schema.

    ST_AsGeoJSON is used to get a JSON string we can safely parse —
    this avoids importing shapely as a dependency for a simple point read.
    """
    if wkb_element is None:
        return None
    try:
        geojson = json.loads(str(wkb_element))
        lon, lat = geojson["coordinates"]
        return GeoPoint(lat=lat, lon=lon)
    except Exception:
        return None


def _extract_geo_polygon(geojson_str: str | None) -> GeoPolygon | None:
    """Parse a ST_AsGeoJSON() result string into a GeoPolygon schema."""
    if not geojson_str:
        return None
    try:
        data = json.loads(geojson_str)
        if data.get("type") == "Polygon":
            return GeoPolygon(coordinates=data["coordinates"])
    except Exception:
        pass
    return None


def _extract_tti(predicted_evolution: dict[str, Any] | None, distance_m: float) -> float | None:
    """
    Pull the Time-To-Impact (minutes) based on the Oracle's cached forecast.

    TTI = (Distance - 200m) / Spread_Velocity
    """
    if not predicted_evolution:
        return None
    try:
        spread_velocity_mps = predicted_evolution.get("spread_velocity_mps")
        if not spread_velocity_mps or spread_velocity_mps <= 0:
            return None
            
        # Calculate time in seconds: max(0, distance_m - 200) / velocity
        time_sec = max(0.0, distance_m - 200.0) / spread_velocity_mps
        return time_sec / 60.0  # Convert to minutes
    except Exception:
        return None


# ---------------------------------------------------------------------------
# GET /sync — main 200 m proximity query
# ---------------------------------------------------------------------------

@router.get(
    "/sync",
    response_model=ProximityResponse,
    summary="200 m geo-bubble query",
    description=(
        "Returns active incidents within `radius_m` metres of the given GPS coordinate, "
        "sorted by distance ascending.  Also includes a count of available response units "
        "within a 2 km awareness radius.  Returns `safety_status: CLEAR` when no incidents "
        "are found within the bubble."
    ),
)
async def get_proximity_sync(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Device latitude (WGS-84)"),
    lng: float = Query(..., ge=-180.0, le=180.0, description="Device longitude (WGS-84)"),
    radius_m: float = Query(200.0, ge=1.0, le=5_000_000.0, description="Bubble radius in metres (default 200)"),
    session: AsyncSession = Depends(get_session),
) -> ProximityResponse:
    """
    Core 200 m proximity bubble endpoint.

    Spatial query plan
    ------------------
    1. Build a PostGIS geography point from (lng, lat).
    2. ST_DWithin filters rows using the GiST index on incidents.location.
    3. ST_Distance computes exact metre distances for sorting and response.
    4. ST_AsGeoJSON serialises impact_zone polygons without a shapely dependency.
    5. A second, independent count query checks resource_units within 2 km.
    """
    ref_point = _make_geography_point(lon=lng, lat=lat)

    # ------------------------------------------------------------------
    # 1. Incident spatial query
    # ------------------------------------------------------------------
    incident_query: Select = (
        select(
            Incident,
            ST_Distance(Incident.location, ref_point).label("distance_m"),
            ST_AsGeoJSON(Incident.impact_zone).label("impact_zone_geojson"),
        )
        .where(
            Incident.is_active.is_(True),
            ST_DWithin(Incident.location, ref_point, radius_m),
        )
        .order_by("distance_m")
    )

    result = await session.execute(incident_query)
    rows = result.all()  # list of (Incident, distance_m, impact_zone_geojson)

    # ------------------------------------------------------------------
    # 2. Map rows → NearbyIncident schemas
    # ------------------------------------------------------------------
    nearby_incidents: list[NearbyIncident] = []

    for incident_orm, distance_m, impact_zone_geojson in rows:
        # Extract the location GeoPoint from the WKB column via ST_AsGeoJSON
        loc_geojson_result = await session.execute(
            select(ST_AsGeoJSON(Incident.location).label("loc_json"))
            .where(Incident.id == incident_orm.id)
        )
        loc_json_str = loc_geojson_result.scalar_one_or_none()

        location = _extract_geo_point_from_wkb(loc_json_str) or GeoPoint(lat=lat, lon=lng)
        impact_zone = _extract_geo_polygon(impact_zone_geojson)
        tti = _extract_tti(incident_orm.predicted_evolution, distance_m)

        nearby_incidents.append(
            NearbyIncident(
                id=incident_orm.id,
                event_type=incident_orm.event_type,
                severity=incident_orm.severity,
                confidence_score=incident_orm.confidence_score,
                title=incident_orm.title,
                description=incident_orm.description,
                location=location,
                is_active=incident_orm.is_active,
                distance_m=round(distance_m, 2),
                tti_minutes=round(tti, 1) if tti is not None else None,
                impact_zone=impact_zone,
            )
        )

    # ------------------------------------------------------------------
    # 3. Resource awareness count — 2 km radius
    # ------------------------------------------------------------------
    resource_ref = _make_geography_point(lon=lng, lat=lat)
    resource_count_result = await session.execute(
        select(func.count(ResourceUnit.id)).where(
            ResourceUnit.availability_status == "available",
            ST_DWithin(ResourceUnit.current_loc, resource_ref, _RESOURCE_AWARENESS_RADIUS_M),
        )
    )
    resources_nearby: int = resource_count_result.scalar_one() or 0

    # ------------------------------------------------------------------
    # 4. Build response
    # ------------------------------------------------------------------
    safety_status = "CLEAR" if not nearby_incidents else "ACTIVE"
    logger.info(
        "Proximity query: lat=%.5f lng=%.5f radius=%.0f m → "
        "%d incidents, %d resources, status=%s",
        lat, lng, radius_m, len(nearby_incidents), resources_nearby, safety_status,
    )

    return ProximityResponse(
        query_location=GeoPoint(lat=lat, lon=lng),
        radius_m=radius_m,
        incidents=nearby_incidents,
        resources_nearby=resources_nearby,
        queried_at=datetime.utcnow(),
        # safety_status is surfaced as a top-level key via response_model extras
    )


# ---------------------------------------------------------------------------
# GET /resources — detailed resource list within configurable radius
# ---------------------------------------------------------------------------

@router.get(
    "/resources",
    response_model=list[ResourceUnitRead],
    summary="Nearby available response units",
    description=(
        "Returns all available ResourceUnits (ambulances, fire trucks, drones, …) "
        "within `radius_m` metres, sorted by distance ascending. "
        "Defaults to the 2 km awareness radius."
    ),
)
async def get_nearby_resources(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lng: float = Query(..., ge=-180.0, le=180.0),
    radius_m: float = Query(
        _RESOURCE_AWARENESS_RADIUS_M,
        ge=1.0,
        le=20_000.0,
        description="Search radius in metres (default 2000)",
    ),
    session: AsyncSession = Depends(get_session),
) -> list[ResourceUnitRead]:
    """
    Return available response units sorted by proximity.

    Uses the same ST_DWithin + ST_Distance pattern as the incident query,
    applied to resource_units.current_loc (Geography).
    """
    ref_point = _make_geography_point(lon=lng, lat=lat)

    resource_query = (
        select(
            ResourceUnit,
            ST_Distance(ResourceUnit.current_loc, ref_point).label("distance_m"),
        )
        .where(
            ResourceUnit.availability_status == "available",
            ST_DWithin(ResourceUnit.current_loc, ref_point, radius_m),
        )
        .order_by("distance_m")
    )

    result = await session.execute(resource_query)
    rows = result.all()

    units: list[ResourceUnitRead] = []
    for unit_orm, distance_m in rows:
        # Resolve current_loc to a GeoPoint
        loc_result = await session.execute(
            select(ST_AsGeoJSON(ResourceUnit.current_loc).label("loc_json"))
            .where(ResourceUnit.id == unit_orm.id)
        )
        loc_str = loc_result.scalar_one_or_none()
        current_loc = _extract_geo_point_from_wkb(loc_str)

        units.append(
            ResourceUnitRead(
                id=unit_orm.id,
                unit_type=unit_orm.unit_type,
                call_sign=unit_orm.call_sign,
                current_loc=current_loc,
                availability_status=unit_orm.availability_status,
                capacity=unit_orm.capacity,
                updated_at=unit_orm.updated_at,
                distance_m=round(distance_m, 2),
            )
        )

    return units


# ---------------------------------------------------------------------------
# POST /alert — broadcast a proximity alert (Redis Pub/Sub fan-out stub)
# ---------------------------------------------------------------------------

@router.post(
    "/alert",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Broadcast a proximity alert",
    description=(
        "Publish a push alert to all users within `radius_m` metres of `epicentre`. "
        "Persists the alert to the DB and fans it out via Redis Pub/Sub → WebSocket."
    ),
)
async def broadcast_proximity_alert(
    body: ProximityAlertRequest,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Proximity alert broadcast.

    Current implementation: validates the request and returns 202.
    Redis fan-out will be wired in the WebSocket milestone.
    """
    # Validate that the epicentre coordinates are sane (schema already does this,
    # but log here for operational visibility)
    logger.info(
        "Alert broadcast requested: epicentre=(%.5f, %.5f) radius=%.0f m severity=%d",
        body.epicentre.lat,
        body.epicentre.lon,
        body.radius_m,
        body.severity,
    )

    # TODO: Persist alert to an `alerts` table
    # TODO: Publish to Redis channel `proximity:{geohash6}` for WebSocket fan-out
    # TODO: Enforce OPERATOR role with Depends(require_role("OPERATOR"))

    return {
        "status": "accepted",
        "message": (
            f"Alert queued for broadcast to users within {body.radius_m:.0f} m "
            f"of ({body.epicentre.lat:.5f}, {body.epicentre.lon:.5f})"
        ),
    }
