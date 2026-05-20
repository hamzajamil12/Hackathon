"""
CIRO Pydantic Schemas — Data Validation Contracts
===================================================
Pure data-shape definitions. No business logic, no DB calls.

Sections:
  1.  Settings           — pydantic-settings app config
  2.  GeoJSON primitives — coordinate + geometry types
  3.  Signal schemas     — ingest, normalised, verified contracts
  4.  Incident schemas   — create / read / update / list
  5.  Simulation schemas — Oracle scenario forecasts
  6.  Response-plan schemas — Tactician deployment instructions
  7.  Proximity schemas  — 200 m geo-bubble request / response
  8.  Agentic trace schemas — AgentThought + AuditTrace (Terminal View)
  9.  Resource schemas   — ResourceUnit read contracts
  10. Pagination helpers
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from pydantic_settings import SettingsConfigDict


# ===========================================================================
# 1. Settings (MOVED TO backend/core/config.py)
# ===========================================================================



# ===========================================================================
# 2. GeoJSON Primitives
# ===========================================================================

class GeoPoint(BaseModel):
    """
    WGS-84 coordinate pair used in request/response payloads.

    Maps to PostGIS Geography(Point, 4326) in the ORM.
    Agents access coordinates as `point.lat` / `point.lon`.
    """
    lat: float = Field(..., ge=-90.0, le=90.0, description="Latitude (WGS-84)")
    lon: float = Field(..., ge=-180.0, le=180.0, description="Longitude (WGS-84)")

    @property
    def as_wkt(self) -> str:
        """Return WKT representation for GeoAlchemy2 inserts: POINT(lon lat)."""
        return f"POINT({self.lon} {self.lat})"

    @property
    def as_geojson(self) -> dict[str, Any]:
        """Return a GeoJSON Point dict."""
        return {"type": "Point", "coordinates": [self.lon, self.lat]}


class GeoPolygon(BaseModel):
    """
    GeoJSON Polygon for impact-zone boundaries (Oracle output).
    Coordinates follow GeoJSON spec: list of rings, each ring a list of [lon, lat] pairs.
    The first ring is the exterior; subsequent rings are holes.
    """
    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]] = Field(
        ...,
        description="GeoJSON Polygon coordinate rings [[lon, lat], ...]",
    )

    @field_validator("coordinates")
    @classmethod
    def rings_must_close(cls, v: list[list[list[float]]]) -> list[list[list[float]]]:
        """Each ring must have >= 4 positions and first == last (closed ring)."""
        for ring in v:
            if len(ring) < 4:
                raise ValueError("Each polygon ring must have at least 4 positions")
            if ring[0] != ring[-1]:
                raise ValueError("Polygon ring must be closed (first == last position)")
        return v


class GeoLineString(BaseModel):
    """GeoJSON LineString for routing paths (Tactician output)."""
    type: Literal["LineString"] = "LineString"
    coordinates: list[list[float]] = Field(
        ...,
        min_length=2,
        description="Ordered [lon, lat] pairs forming the route",
    )


# ===========================================================================
# 3. Signal Schemas
# ===========================================================================

# Allowed signal source categories — mirrors SignalSource enum in ORM
SourceType = Literal["IOT", "SOCIAL", "OFFICIAL", "SATELLITE", "MANUAL"]


class SignalCreate(BaseModel):
    """
    Request body for POST /api/v1/signals/ingest.

    The caller submits raw, unvalidated data from any source. The Ingestor
    agent is responsible for normalising `raw_data` into a CrisisSignal.
    """
    source_type: SourceType = Field(..., description="Origin category of this signal")
    raw_data: dict[str, Any] = Field(
        ...,
        description="Source-specific payload exactly as received — schema-free JSONB",
    )
    location: GeoPoint | None = Field(
        None,
        description="Best-effort geo-point extracted before pipeline processing",
    )
    received_at: datetime | None = Field(
        None,
        description="Source timestamp; defaults to server ingestion time if omitted",
    )


class SignalRead(BaseModel):
    """Read schema for a SignalStaging row — returned by GET /signals/{id}."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_type: str
    raw_data: dict[str, Any]
    location: GeoPoint | None = None
    received_at: datetime
    processed: bool
    incident_id: uuid.UUID | None = None
    trace_id: uuid.UUID | None = None


class SignalAckResponse(BaseModel):
    """Immediate 202 acknowledgement returned after /signals/ingest."""
    trace_id: uuid.UUID
    signal_id: uuid.UUID
    status: Literal["queued", "processing", "rejected"]
    message: str | None = None


class CrisisSignal(BaseModel):
    """
    Normalised signal produced by IngestorAgent.
    Contract flowing into SkepticAgent.
    """
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    event_type: str
    severity: int = Field(..., ge=1, le=5)
    title: str
    description: str | None = None
    location: GeoPoint
    source_type: str
    raw_data: dict[str, Any]
    ingestor_confidence: float = Field(..., ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class VerifiedSignal(CrisisSignal):
    """
    Signal enriched by SkepticAgent with verification metadata.
    Contract flowing into OracleAgent.
    """
    is_verified: bool
    verification_confidence: float = Field(..., ge=0.0, le=1.0)
    disinformation_flag: bool = False
    corroboration_sources: list[str] = Field(default_factory=list)


# ===========================================================================
# 4. Incident Schemas
# ===========================================================================

# Allowed event categories — mirrors EventType enum in ORM
EventTypeStr = Literal[
    "FLOOD", "FIRE", "EARTHQUAKE", "TSUNAMI",
    "HURRICANE", "CHEMICAL", "PANDEMIC", "CIVIL", "UNKNOWN",
]


class IncidentCreate(BaseModel):
    """
    Body for POST /api/v1/incidents — manual incident creation by an operator
    or as the output of the Ingestor pipeline writing to the DB.
    """
    event_type: EventTypeStr
    severity: int = Field(..., ge=1, le=5, description="1 = minor, 5 = catastrophic")
    title: str = Field(..., min_length=3, max_length=256)
    description: str | None = None
    location: GeoPoint
    impact_zone: GeoPolygon | None = Field(
        None,
        description="Initial impact polygon; updated later by OracleAgent",
    )
    affected_radius_m: float | None = Field(
        None, ge=0, description="Fallback circular radius when impact_zone is absent",
    )
    source: str | None = Field(None, max_length=128)
    confidence_score: float = Field(
        0.0, ge=0.0, le=1.0,
        description="Initial confidence — updated by SkepticAgent",
    )


class IncidentUpdate(BaseModel):
    """
    Body for PATCH /api/v1/incidents/{id}.

    All fields are optional; only provided fields are updated (partial update).
    Operators use this to resolve incidents or correct automated classifications.
    """
    event_type: EventTypeStr | None = None
    severity: int | None = Field(None, ge=1, le=5)
    title: str | None = Field(None, min_length=3, max_length=256)
    description: str | None = None
    is_active: bool | None = None
    resolved_at: datetime | None = None
    confidence_score: float | None = Field(None, ge=0.0, le=1.0)
    impact_zone: GeoPolygon | None = None
    affected_radius_m: float | None = Field(None, ge=0)
    predicted_evolution: dict[str, Any] | None = Field(
        None,
        description="OracleAgent updates this with the latest SimulationResult",
    )

    @model_validator(mode="after")
    def resolve_requires_timestamp(self) -> "IncidentUpdate":
        """If is_active is set to False, resolved_at must be provided."""
        if self.is_active is False and self.resolved_at is None:
            raise ValueError("resolved_at is required when marking an incident inactive")
        return self


class IncidentRead(BaseModel):
    """
    Full incident record returned from GET /api/v1/incidents/{id}.
    ConfigDict(from_attributes=True) enables direct ORM → schema conversion:

        session.get(Incident, id) → IncidentRead.model_validate(orm_obj)
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    severity: int
    confidence_score: float
    title: str
    description: str | None
    location: GeoPoint
    impact_zone: GeoPolygon | None = None
    affected_radius_m: float | None
    predicted_evolution: dict[str, Any] | None
    is_active: bool
    source: str | None
    started_at: datetime
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class IncidentSummary(BaseModel):
    """
    Compact incident projection for list endpoints and proximity responses.
    Omits large JSONB fields to keep list payloads lightweight.
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    severity: int
    confidence_score: float
    title: str
    location: GeoPoint
    is_active: bool


class IncidentListResponse(BaseModel):
    """Paginated list of incidents."""
    items: list[IncidentSummary]
    total: int
    limit: int
    offset: int


# ===========================================================================
# 5. Simulation Schemas  (Oracle output)
# ===========================================================================

class ScenarioForecast(BaseModel):
    """A single simulated scenario produced by OracleAgent."""
    scenario_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    probability: float = Field(..., ge=0.0, le=1.0, description="Likelihood this scenario materialises")
    impact_score: float = Field(..., ge=0.0, le=10.0, description="Weighted severity × breadth score")
    time_horizon_hours: float = Field(..., gt=0, description="Forecast window in hours")
    affected_area: GeoPolygon | None = Field(None, description="Projected impact polygon")
    narrative_summary: str = Field(..., description="LLM-generated plain-language scenario description")
    tti_minutes: float | None = Field(
        None, ge=0,
        description="Predicted Time-To-Impact in minutes for the closest at-risk zone",
    )


class SimulationResult(BaseModel):
    """OracleAgent output — ranked list of scenario forecasts."""
    signal_id: uuid.UUID
    incident_id: uuid.UUID | None = None
    scenarios: list[ScenarioForecast] = Field(..., min_length=1)
    simulation_run_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def top_scenario(self) -> ScenarioForecast:
        """Return the highest-probability scenario."""
        return max(self.scenarios, key=lambda s: s.probability)


# ===========================================================================
# 6. Response-Plan Schemas  (Tactician output)
# ===========================================================================

class DeploymentInstruction(BaseModel):
    """A single unit assignment within a ResponsePlan."""
    unit_id: uuid.UUID
    unit_type: str
    call_sign: str
    target_location: GeoPoint
    route: GeoLineString | None = Field(None, description="Optimal route as a GeoJSON LineString")
    priority: int = Field(..., ge=1, description="Dispatch priority — 1 is highest")
    eta_minutes: float | None = Field(None, ge=0)
    instructions: str | None = None


class ResponsePlan(BaseModel):
    """TacticianAgent output — ordered deployment instructions for a crisis event."""
    plan_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    incident_id: uuid.UUID | None = None
    deployments: list[DeploymentInstruction] = Field(..., min_length=1)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    rationale: str | None = Field(None, description="LLM narrative justifying the allocation decisions")


# ===========================================================================
# 7. Proximity Schemas — 200 m Geo-Bubble
# ===========================================================================

class ProximityRequest(BaseModel):
    """
    Query parameters for GET /api/v1/proximity/nearby.

    The mobile client sends the device's current GPS fix.
    Both `lat` and `lng` are required (uses `lng` to match GeoJSON convention
    for longitude on the frontend while keeping `lat` consistent).
    """
    lat: float = Field(..., ge=-90.0, le=90.0, description="Device latitude (WGS-84)")
    lng: float = Field(..., ge=-180.0, le=180.0, description="Device longitude (WGS-84)")
    radius_m: float = Field(200.0, ge=1.0, le=5_000.0, description="Search radius in metres")

    @property
    def as_geo_point(self) -> GeoPoint:
        """Convert to the canonical GeoPoint schema (lon→lon, lng→lon)."""
        return GeoPoint(lat=self.lat, lon=self.lng)


class NearbyIncident(BaseModel):
    """
    An incident augmented with proximity-specific computed fields.
    Returned as elements of ProximityResponse.incidents.
    """
    model_config = ConfigDict(from_attributes=True)

    # Core incident fields
    id: uuid.UUID
    event_type: str
    severity: int = Field(..., ge=1, le=5)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    title: str
    description: str | None = None
    location: GeoPoint
    is_active: bool

    # Proximity-computed fields (set by the API layer after the ST_Distance query)
    distance_m: float = Field(
        ..., ge=0,
        description="Straight-line distance in metres from the requester to the incident epicentre",
    )
    tti_minutes: float | None = Field(
        None, ge=0,
        description=(
            "Predicted Time-To-Impact in minutes drawn from the top OracleAgent "
            "scenario stored in incident.predicted_evolution. None if no forecast exists."
        ),
    )
    impact_zone: GeoPolygon | None = Field(
        None,
        description="Current impact boundary polygon — rendered as a map overlay",
    )


class ProximityResponse(BaseModel):
    """
    Response envelope for GET /api/v1/proximity/nearby.

    Returned to the mobile app to populate the 200 m geo-bubble overlay.
    """
    query_location: GeoPoint
    radius_m: float
    incidents: list[NearbyIncident] = Field(
        default_factory=list,
        description="Active incidents within radius_m, sorted by distance_m ascending",
    )
    resources_nearby: int = Field(
        0,
        description="Count of available ResourceUnits within radius_m (detail via /proximity/resources)",
    )
    queried_at: datetime = Field(default_factory=datetime.utcnow)


class ProximityAlertRequest(BaseModel):
    """Request body for POST /api/v1/proximity/alert."""
    epicentre: GeoPoint
    radius_m: float = Field(200.0, ge=1.0, le=5_000.0)
    message: str = Field(..., min_length=5, max_length=1_024)
    severity: int = Field(..., ge=1, le=5)


# ===========================================================================
# 8. Agentic Trace Schemas — Terminal View
# ===========================================================================

class AgentThought(BaseModel):
    """
    A single agent 'thought' emitted during a pipeline reasoning session.

    This is the primary schema for the mobile Terminal View — each row
    in the live log corresponds to one AgentThought.

    Mapping to ORM
    --------------
    AgentThought serialises from an AgentStep row:
        agent_id         ← agent_steps.id
        agent_name       ← agent_steps.agent_name
        message          ← top-level summary string (derived from output_payload or error)
        internal_monologue ← agent_steps.thought_process (full ADK reasoning trace)
        confidence_score ← agent_steps.confidence_after
        confidence_delta ← agent_steps.confidence_delta
        timestamp        ← agent_steps.created_at
        latency_ms       ← agent_steps.latency_ms
        is_error         ← agent_steps.error IS NOT NULL
    """
    model_config = ConfigDict(from_attributes=True)

    # Identity
    agent_id: uuid.UUID = Field(..., description="agent_steps.id — unique step identifier")
    trace_id: uuid.UUID = Field(..., description="Parent AuditTrace ID")
    step_index: int = Field(..., ge=0, description="0-based execution order within the trace")
    agent_name: str = Field(
        ...,
        description="Agent that produced this thought (ingestor | skeptic | oracle | tactician)",
    )

    # Terminal display fields
    message: str = Field(
        ...,
        description=(
            "One-line human-readable summary of what this agent did or decided. "
            "Rendered as the primary text in the Terminal View log row."
        ),
    )
    internal_monologue: dict[str, Any] | None = Field(
        None,
        description=(
            "Full ADK structured reasoning trace for this step. "
            "Schema: {reasoning_steps, tool_calls, citations, intermediate_outputs}. "
            "Expandable in the Terminal View for deep inspection."
        ),
    )

    # Confidence tracking
    confidence_score: float | None = Field(
        None, ge=0.0, le=1.0,
        description="Cumulative pipeline confidence after this agent ran [0.0–1.0]",
    )
    confidence_delta: float | None = Field(
        None,
        description=(
            "Change in confidence this agent introduced. "
            "Negative = agent raised doubt (e.g. Skeptic flagged disinformation)."
        ),
    )

    # Performance & status
    latency_ms: int | None = Field(None, ge=0, description="Wall-clock execution time in milliseconds")
    is_error: bool = Field(False, description="True if this step raised an unhandled exception")
    error_detail: str | None = Field(None, description="Exception message — set when is_error=True")

    # Timestamp
    timestamp: datetime = Field(
        ...,
        description="UTC timestamp of when this thought was recorded (agent_steps.created_at)",
    )


class AgentThoughtList(BaseModel):
    """Ordered list of AgentThought objects for a single pipeline run."""
    trace_id: uuid.UUID
    thoughts: list[AgentThought] = Field(
        ...,
        description="Agent thoughts ordered by step_index ascending",
    )
    total: int


class AuditTraceRead(BaseModel):
    """
    Full audit trace record for GET /api/v1/traces/{id}.
    Includes all child AgentThought rows for Terminal View rendering.
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID | None
    signal_id: uuid.UUID | None
    status: str
    pipeline_run_at: datetime
    completed_at: datetime | None
    summary_metrics: dict[str, Any] | None = Field(
        None,
        description=(
            "Post-run KPIs: {total_latency_ms, agents_invoked, "
            "final_confidence, scenario_count, plan_generated}"
        ),
    )
    redacted: bool
    thoughts: list[AgentThought] = Field(
        default_factory=list,
        description="Ordered AgentThought list — drives the Terminal View",
    )


class AuditTraceListResponse(BaseModel):
    """Paginated list of AuditTrace summaries (thoughts omitted for list view)."""
    items: list[AuditTraceRead]
    total: int
    limit: int
    offset: int


# ===========================================================================
# 9. Resource Schemas
# ===========================================================================

class ResourceUnitRead(BaseModel):
    """Read schema for a ResourceUnit — returned by /proximity/resources."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    unit_type: str
    call_sign: str
    current_loc: GeoPoint | None = None
    availability_status: str
    capacity: dict[str, Any] | None = None
    updated_at: datetime

    # Proximity-computed (set by API layer)
    distance_m: float | None = Field(None, ge=0, description="Distance from query point in metres")
    eta_minutes: float | None = Field(None, ge=0, description="Estimated travel time to incident")


# ===========================================================================
# 10. Pagination Helper
# ===========================================================================

class PaginationParams(BaseModel):
    """
    Reusable pagination query-parameter schema.

    Usage in a FastAPI route::

        @router.get("/incidents")
        async def list_incidents(p: PaginationParams = Depends()):
            ...
    """
    limit: int = Field(50, ge=1, le=500, description="Max records to return")
    offset: int = Field(0, ge=0, description="Number of records to skip")
