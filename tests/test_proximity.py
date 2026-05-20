"""
Tests — Proximity API  (backend/api/proximity.py)
==================================================
Tests are structured in three layers:

  Layer 1 — Unit tests (no DB, no network)
      Test pure helper functions: _extract_tti, _extract_geo_polygon,
      _extract_geo_point_from_wkb, ProximityRequest schema validation.

  Layer 2 — Integration tests (real async DB via pytest-asyncio + SQLAlchemy)
      Spin up a test PostGIS database, seed fixtures, and call the endpoint
      handler functions directly via the AsyncSession.

  Layer 3 — HTTP-layer tests (FastAPI TestClient / AsyncClient)
      Drive the full ASGI stack with a mocked DB session dependency so
      these tests run without a live Postgres instance.

Run all tests:
    pytest tests/test_proximity.py -v

Run only unit tests (no DB required):
    pytest tests/test_proximity.py -v -m unit

Run only HTTP-layer tests:
    pytest tests/test_proximity.py -v -m http

Dependencies (add to requirements-dev.txt):
    pytest>=8.2
    pytest-asyncio>=0.23
    httpx>=0.27         # AsyncClient for ASGI tests
    pytest-mock>=3.14
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient

# ---------------------------------------------------------------------------
# We import the app lazily inside fixtures to avoid triggering Settings
# validation (which requires .env) at collection time.
# ---------------------------------------------------------------------------


# ===========================================================================
# Helpers used by fixtures
# ===========================================================================

def _make_incident_orm(
    *,
    event_type: str = "FLOOD",
    severity: int = 3,
    confidence_score: float = 0.85,
    title: str = "Test flood",
    description: str | None = "A test incident",
    is_active: bool = True,
    predicted_evolution: dict[str, Any] | None = None,
) -> MagicMock:
    """Build a mock Incident ORM object with all columns populated."""
    obj = MagicMock()
    obj.id = uuid.uuid4()
    obj.event_type = event_type
    obj.severity = severity
    obj.confidence_score = confidence_score
    obj.title = title
    obj.description = description
    obj.is_active = is_active
    obj.predicted_evolution = predicted_evolution
    obj.impact_zone = None
    return obj


def _make_resource_orm(*, availability_status: str = "available") -> MagicMock:
    obj = MagicMock()
    obj.id = uuid.uuid4()
    obj.unit_type = "AMBULANCE"
    obj.call_sign = "AMB-01"
    obj.availability_status = availability_status
    obj.capacity = {"personnel": 2}
    obj.updated_at = datetime.utcnow()
    return obj


# ===========================================================================
# Layer 1 — Pure unit tests  (no DB, no network)
# ===========================================================================

class TestExtractTTI:
    """Unit tests for the _extract_tti helper."""

    def test_returns_none_when_no_evolution(self):
        from backend.api.proximity import _extract_tti
        assert _extract_tti(None, 1200.0) is None

    def test_returns_none_when_spread_velocity_missing(self):
        from backend.api.proximity import _extract_tti
        assert _extract_tti({}, 1200.0) is None

    def test_returns_none_when_spread_velocity_zero(self):
        from backend.api.proximity import _extract_tti
        assert _extract_tti({"spread_velocity_mps": 0.0}, 1200.0) is None

    def test_calculates_tti_outside_bubble(self):
        from backend.api.proximity import _extract_tti
        evolution = {"spread_velocity_mps": 2.5}
        # 1200m distance - 200m = 1000m / 2.5 mps = 400 sec / 60 = 6.666 min
        result = _extract_tti(evolution, 1200.0)
        assert result is not None
        assert round(result, 2) == 6.67

    def test_handles_missing_tti_inside_bubble(self):
        from backend.api.proximity import _extract_tti
        evolution = {"spread_velocity_mps": 2.5}
        # 150m distance - 200m = 0m / 2.5 mps = 0 min
        assert _extract_tti(evolution, 150.0) == 0.0

    def test_handles_malformed_evolution(self):
        from backend.api.proximity import _extract_tti
        assert _extract_tti("not-a-dict", 1200.0) is None  # type: ignore[arg-type]
        assert _extract_tti({"scenarios": "bad"}, 1200.0) is None


class TestExtractGeoPolygon:
    """Unit tests for the _extract_geo_polygon helper."""

    def test_returns_none_for_none_input(self):
        from backend.api.proximity import _extract_geo_polygon
        assert _extract_geo_polygon(None) is None

    def test_returns_none_for_non_polygon_type(self):
        from backend.api.proximity import _extract_geo_polygon
        geojson = json.dumps({"type": "Point", "coordinates": [0, 0]})
        assert _extract_geo_polygon(geojson) is None

    def test_parses_valid_polygon(self):
        from backend.api.proximity import _extract_geo_polygon
        from backend.schemas.pydantic_models import GeoPolygon
        ring = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
        geojson = json.dumps({"type": "Polygon", "coordinates": [ring]})
        result = _extract_geo_polygon(geojson)
        assert isinstance(result, GeoPolygon)
        assert result.coordinates[0] == ring

    def test_handles_malformed_json(self):
        from backend.api.proximity import _extract_geo_polygon
        assert _extract_geo_polygon("not-json{{{") is None


class TestProximitySchemas:
    """Unit tests for Pydantic proximity schemas."""

    def test_proximity_request_as_geo_point_converts_lng_to_lon(self):
        from backend.schemas.pydantic_models import ProximityRequest
        req = ProximityRequest(lat=51.5, lng=-0.1)
        gp = req.as_geo_point
        assert gp.lat == 51.5
        assert gp.lon == -0.1

    def test_proximity_request_rejects_out_of_range_lat(self):
        from backend.schemas.pydantic_models import ProximityRequest
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            ProximityRequest(lat=91.0, lng=0.0)

    def test_nearby_incident_requires_distance_m(self):
        from backend.schemas.pydantic_models import GeoPoint, NearbyIncident
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            NearbyIncident(
                id=uuid.uuid4(),
                event_type="FLOOD",
                severity=3,
                confidence_score=0.8,
                title="x",
                location=GeoPoint(lat=0, lon=0),
                is_active=True,
                # distance_m intentionally omitted
            )

    def test_nearby_incident_safety_status_clear_when_empty_list(self):
        """ProximityResponse with empty incidents list — logical CLEAR state."""
        from backend.schemas.pydantic_models import GeoPoint, ProximityResponse
        resp = ProximityResponse(
            query_location=GeoPoint(lat=51.5, lon=-0.1),
            radius_m=200,
            incidents=[],
            resources_nearby=5,
        )
        assert resp.incidents == []
        assert resp.resources_nearby == 5

    def test_geo_polygon_ring_must_close(self):
        from backend.schemas.pydantic_models import GeoPolygon
        import pydantic
        open_ring = [[0, 0], [1, 0], [1, 1], [0, 1]]  # first != last
        with pytest.raises(pydantic.ValidationError):
            GeoPolygon(coordinates=[open_ring])

    def test_geo_polygon_ring_too_short(self):
        from backend.schemas.pydantic_models import GeoPolygon
        import pydantic
        short_ring = [[0, 0], [1, 0], [0, 0]]  # only 3 positions
        with pytest.raises(pydantic.ValidationError):
            GeoPolygon(coordinates=[short_ring])


# ===========================================================================
# Layer 2 — HTTP-layer tests  (mocked DB session)
# ===========================================================================

@pytest.fixture
def mock_session():
    """
    Async mock that replaces the AsyncSession returned by get_session.
    Each test configures session.execute.return_value as needed.
    """
    session = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


@pytest.fixture
def app_with_mock_session(mock_session):
    """
    Return the FastAPI app with get_session dependency overridden to return
    the mock session.  Avoids needing a live DB for HTTP-layer tests.
    """
    from backend.main import app
    from backend.db.session import get_session

    async def override_get_session():
        yield mock_session

    app.dependency_overrides[get_session] = override_get_session
    yield app
    app.dependency_overrides.clear()


@pytest.mark.asyncio
@pytest.mark.http
class TestProximityEndpointHTTP:
    """HTTP-layer tests using httpx.AsyncClient against the ASGI app."""

    async def test_sync_returns_200_with_clear_status_when_no_incidents(
        self, app_with_mock_session, mock_session
    ):
        """GET /sync with no incidents in DB → 200, empty list, resources_nearby=0."""
        # Incident query → empty
        incident_result = MagicMock()
        incident_result.all.return_value = []

        # Resource count query → 0
        resource_count_result = MagicMock()
        resource_count_result.scalar_one.return_value = 0

        mock_session.execute.side_effect = [incident_result, resource_count_result]

        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.get(
                "/api/v1/proximity/sync",
                params={"lat": 51.5074, "lng": -0.1278, "radius_m": 200},
            )

        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert data["incidents"] == []
        assert data["resources_nearby"] == 0
        assert data["radius_m"] == 200.0

    async def test_sync_rejects_lat_out_of_range(self, app_with_mock_session):
        """GET /sync with lat=999 → 422 Unprocessable Entity."""
        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.get(
                "/api/v1/proximity/sync",
                params={"lat": 999.0, "lng": 0.0},
            )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    async def test_sync_uses_default_radius_of_200(self, app_with_mock_session, mock_session):
        """Omitting radius_m should default to 200 m."""
        incident_result = MagicMock()
        incident_result.all.return_value = []
        resource_count_result = MagicMock()
        resource_count_result.scalar_one.return_value = 0
        mock_session.execute.side_effect = [incident_result, resource_count_result]

        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.get(
                "/api/v1/proximity/sync",
                params={"lat": 0.0, "lng": 0.0},
            )

        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["radius_m"] == 200.0

    async def test_resources_endpoint_returns_empty_list(
        self, app_with_mock_session, mock_session
    ):
        """GET /resources with no units → 200, []."""
        result = MagicMock()
        result.all.return_value = []
        mock_session.execute.return_value = result

        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.get(
                "/api/v1/proximity/resources",
                params={"lat": 51.5, "lng": -0.1},
            )

        assert resp.status_code == status.HTTP_200_OK
        assert resp.json() == []

    async def test_alert_returns_202(self, app_with_mock_session, mock_session):
        """POST /alert → 202 Accepted."""
        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/v1/proximity/alert",
                json={
                    "epicentre": {"lat": 51.5, "lon": -0.1},
                    "radius_m": 200,
                    "message": "Evacuation required immediately",
                    "severity": 4,
                },
            )

        assert resp.status_code == status.HTTP_202_ACCEPTED
        assert resp.json()["status"] == "accepted"

    async def test_alert_rejects_too_short_message(self, app_with_mock_session):
        """POST /alert with a message shorter than 5 chars → 422."""
        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/v1/proximity/alert",
                json={
                    "epicentre": {"lat": 51.5, "lon": -0.1},
                    "radius_m": 200,
                    "message": "Hi",   # too short (< 5 chars)
                    "severity": 4,
                },
            )

        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    async def test_resources_rejects_radius_above_20km(self, app_with_mock_session):
        """GET /resources with radius_m > 20 000 → 422."""
        async with AsyncClient(
            transport=ASGITransport(app=app_with_mock_session), base_url="http://test"
        ) as client:
            resp = await client.get(
                "/api/v1/proximity/resources",
                params={"lat": 0.0, "lng": 0.0, "radius_m": 25_000},
            )
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ===========================================================================
# Layer 3 — Helper function edge-case unit tests
# ===========================================================================

class TestMakeGeographyPoint:
    """Verify the SQL expression builder doesn't raise at construction time."""

    def test_builds_without_error(self):
        from backend.api.proximity import _make_geography_point
        expr = _make_geography_point(lon=-0.1278, lat=51.5074)
        # We can't execute it without a DB, but we can confirm it's a SQLAlchemy element
        assert expr is not None

    def test_antimeridian_coordinates(self):
        from backend.api.proximity import _make_geography_point
        expr = _make_geography_point(lon=180.0, lat=0.0)
        assert expr is not None

    def test_south_pole(self):
        from backend.api.proximity import _make_geography_point
        expr = _make_geography_point(lon=0.0, lat=-90.0)
        assert expr is not None


class TestExtractGeoPointFromWKB:
    """Unit tests for the WKB → GeoPoint helper."""

    def test_returns_none_for_none_input(self):
        from backend.api.proximity import _extract_geo_point_from_wkb
        assert _extract_geo_point_from_wkb(None) is None

    def test_parses_geojson_point_string(self):
        from backend.api.proximity import _extract_geo_point_from_wkb
        from backend.schemas.pydantic_models import GeoPoint
        geojson_str = json.dumps({"type": "Point", "coordinates": [-0.1278, 51.5074]})
        result = _extract_geo_point_from_wkb(geojson_str)
        assert isinstance(result, GeoPoint)
        assert result.lat == pytest.approx(51.5074)
        assert result.lon == pytest.approx(-0.1278)

    def test_returns_none_for_malformed_json(self):
        from backend.api.proximity import _extract_geo_point_from_wkb
        assert _extract_geo_point_from_wkb("not-json") is None
