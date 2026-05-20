"""
Incident ORM Models
---------------------
SQLAlchemy / GeoAlchemy2 model definitions for crisis incident records,
raw signal staging, and deployable resource units.

Design notes:
  - `location`  uses Geography(Point, 4326)   — spherical distance math, no SRID
    conversion needed; ST_DWithin treats units as metres automatically.
  - `impact_zone` uses Geometry(Polygon, 4326) — planar polygon for rendering
    impact boundaries on the map; stored as WKB and serialisable to GeoJSON.
  - `predicted_evolution` (JSONB) holds the Oracle agent's ranked scenario
    forecasts so the latest prediction is always co-located with the incident
    record and accessible without a JOIN.
  - Table-level `__table_args__` declare the GiST spatial indexes and CHECK
    constraints so they survive Alembic `--autogenerate` round-trips.

Tables:
  - incidents        : Core crisis event entities
  - signals_staging  : Raw ingested signals before pipeline processing
  - resource_units   : Deployable response assets with live GPS position
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geography, Geometry
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from backend.db.base import Base


# ===========================================================================
# Enumerations  (stored as TEXT in Postgres for forward-compatibility)
# ===========================================================================

class EventType(str, enum.Enum):
    FLOOD      = "FLOOD"
    FIRE       = "FIRE"
    EARTHQUAKE = "EARTHQUAKE"
    TSUNAMI    = "TSUNAMI"
    HURRICANE  = "HURRICANE"
    CHEMICAL   = "CHEMICAL"
    PANDEMIC   = "PANDEMIC"
    CIVIL      = "CIVIL"
    UNKNOWN    = "UNKNOWN"


class SignalSource(str, enum.Enum):
    IOT       = "IOT"
    SOCIAL    = "SOCIAL"
    OFFICIAL  = "OFFICIAL"
    SATELLITE = "SATELLITE"
    MANUAL    = "MANUAL"


class UnitStatus(str, enum.Enum):
    AVAILABLE = "available"
    DEPLOYED  = "deployed"
    OFFLINE   = "offline"
    EN_ROUTE  = "en_route"


# ===========================================================================
# Incident
# ===========================================================================

class Incident(Base):
    """
    Core crisis event entity.

    Spatial columns
    ---------------
    location    : Geography(Point, 4326)
        Epicentre of the event.  Enables sub-metre distance calculations via
        ST_DWithin / ST_Distance without SRID conversion.  GiST-indexed.

    impact_zone : Geometry(Polygon, 4326)
        2-D polygon representing the current estimated impact boundary.
        Populated by the Oracle agent and updated as the crisis evolves.
        Stored as WKB; use `func.ST_AsGeoJSON(Incident.impact_zone)` to
        serialise to a GeoJSON string in queries.

    Audit columns
    -------------
    predicted_evolution : JSONB
        The latest SimulationResult payload from OracleAgent — a ranked list
        of ScenarioForecast dicts.  Co-locating this with the incident avoids
        a JOIN on every proximity query.
    """

    __tablename__ = "incidents"

    # ------------------------------------------------------------------
    # Primary key
    # ------------------------------------------------------------------
    id: uuid.UUID = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="UUIDv4 primary key",
    )

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    event_type: str = Column(
        String(64),
        nullable=False,
        comment="Canonical event category — see EventType enum",
    )
    severity: int = Column(
        SmallInteger,
        nullable=False,
        comment="Severity 1 (minor) – 5 (catastrophic)",
    )
    confidence_score: float = Column(
        Float,
        nullable=False,
        default=0.0,
        comment="Aggregate verification confidence from SkepticAgent [0.0–1.0]",
    )
    title: str = Column(Text, nullable=False)
    description: str | None = Column(Text)
    source: str | None = Column(
        String(128),
        comment="Originating data-source identifier or feed name",
    )

    # ------------------------------------------------------------------
    # Spatial — epicentre (spherical, metre-accurate)
    # ------------------------------------------------------------------
    location = Column(
        Geography(geometry_type="POINT", srid=4326),
        nullable=False,
        comment="Epicentre point (WGS-84 Geography). GiST-indexed.",
    )

    # ------------------------------------------------------------------
    # Spatial — impact boundary (planar polygon for rendering)
    # ------------------------------------------------------------------
    impact_zone = Column(
        Geometry(geometry_type="POLYGON", srid=4326),
        nullable=True,
        comment=(
            "Current estimated impact polygon (WGS-84 Geometry). "
            "Updated by OracleAgent as the crisis evolves. GiST-indexed."
        ),
    )
    affected_radius_m: float | None = Column(
        Float,
        comment="Simple circular fallback radius in metres when impact_zone is unavailable",
    )

    # ------------------------------------------------------------------
    # Oracle forecast cache
    # ------------------------------------------------------------------
    predicted_evolution: dict[str, Any] | None = Column(
        JSONB,
        comment=(
            "Latest SimulationResult from OracleAgent. "
            "Schema: {scenarios: [ScenarioForecast], simulation_run_at: ISO8601}"
        ),
    )

    # ------------------------------------------------------------------
    # Tactician resource allocation plan
    # ------------------------------------------------------------------
    tactical_plan: dict[str, Any] | None = Column(
        JSONB,
        comment=(
            "Latest AllocationPlan from TacticianAgent. "
            "Schema: {assigned_resource_ids: [UUID], priority_level: str, deployment_strategy: str}"
        ),
    )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    is_active: bool = Column(Boolean, nullable=False, default=True, index=True)
    started_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    resolved_at: datetime | None = Column(DateTime(timezone=True))

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------
    created_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------
    audit_traces: list["AuditTrace"] = relationship(  # type: ignore[name-defined]
        "AuditTrace",
        back_populates="incident",
        cascade="all, delete-orphan",
        lazy="select",
    )
    staged_signals: list["SignalStaging"] = relationship(
        "SignalStaging",
        back_populates="incident",
        cascade="all, delete-orphan",
        lazy="select",
    )

    # ------------------------------------------------------------------
    # Table-level constraints & indexes
    # ------------------------------------------------------------------
    __table_args__ = (
        CheckConstraint("severity BETWEEN 1 AND 5", name="ck_incident_severity"),
        CheckConstraint(
            "confidence_score BETWEEN 0.0 AND 1.0",
            name="ck_incident_confidence_score",
        ),
        # GiST index on the epicentre point
        Index("ix_incidents_location", "location", postgresql_using="gist"),
        # GiST index on the impact polygon
        Index("ix_incidents_impact_zone", "impact_zone", postgresql_using="gist"),
        # Partial B-tree index — only active incidents queried in hot paths
        Index(
            "ix_incidents_active",
            "is_active",
            postgresql_where="is_active = TRUE",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Incident id={self.id} type={self.event_type} "
            f"severity={self.severity} active={self.is_active}>"
        )


# ===========================================================================
# SignalStaging
# ===========================================================================

class SignalStaging(Base):
    """
    Staging area for raw signals before ADK pipeline processing.

    A signal enters here the moment it is received by the /signals/ingest
    endpoint.  The IngestorAgent reads unprocessed rows, runs its fusion
    logic, and flips `processed = True` once a pipeline run has been
    triggered.  The `trace_id` FK is set at that point so the raw signal
    can be traced all the way to the final ResponsePlan.
    """

    __tablename__ = "signals_staging"

    # ------------------------------------------------------------------
    # Primary key
    # ------------------------------------------------------------------
    id: uuid.UUID = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # ------------------------------------------------------------------
    # Source metadata
    # ------------------------------------------------------------------
    source_type: str = Column(
        String(32),
        nullable=False,
        comment="Signal origin category — see SignalSource enum",
    )

    # ------------------------------------------------------------------
    # Raw payload (schema-free JSONB for heterogeneous sources)
    # ------------------------------------------------------------------
    raw_data: dict[str, Any] = Column(
        JSONB,
        nullable=False,
        comment=(
            "Source-specific raw payload exactly as received. "
            "The IngestorAgent normalises this into a CrisisSignal."
        ),
    )

    # ------------------------------------------------------------------
    # Spatial — best-effort location extracted from raw_data
    # ------------------------------------------------------------------
    location = Column(
        Geography(geometry_type="POINT", srid=4326),
        nullable=True,
        comment="Geo-point extracted from raw_data before normalisation. GiST-indexed.",
    )

    # ------------------------------------------------------------------
    # Pipeline linkage
    # ------------------------------------------------------------------
    incident_id: uuid.UUID | None = Column(
        UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Set once the signal is linked to a confirmed Incident",
    )
    trace_id: uuid.UUID | None = Column(
        UUID(as_uuid=True),
        ForeignKey("audit_traces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="FK to audit_traces once the ADK pipeline run is initiated",
    )
    processed: bool = Column(
        Boolean,
        nullable=False,
        default=False,
        comment="True once the IngestorAgent has consumed this signal",
    )

    # ------------------------------------------------------------------
    # Timestamp
    # ------------------------------------------------------------------
    received_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------
    incident: "Incident | None" = relationship(
        "Incident",
        back_populates="staged_signals",
        lazy="select",
    )

    # ------------------------------------------------------------------
    # Table-level constraints & indexes
    # ------------------------------------------------------------------
    __table_args__ = (
        # Partial index — hot path for the Ingestor polling unprocessed rows
        Index(
            "ix_signals_staging_unprocessed",
            "processed",
            postgresql_where="processed = FALSE",
        ),
        Index("ix_signals_staging_location", "location", postgresql_using="gist"),
    )

    def __repr__(self) -> str:
        return (
            f"<SignalStaging id={self.id} source={self.source_type} "
            f"processed={self.processed}>"
        )


# ===========================================================================
# ResourceUnit
# ===========================================================================

class ResourceUnit(Base):
    """
    A deployable emergency response asset.

    Tracks live GPS position so the TacticianAgent can calculate
    real-time proximity and ETA to incident sites.

    `capacity` JSONB schema (example)::

        {
            "personnel": 4,
            "equipment": ["defibrillator", "stretcher"],
            "max_range_km": 150
        }
    """

    __tablename__ = "resource_units"

    # ------------------------------------------------------------------
    # Primary key
    # ------------------------------------------------------------------
    id: uuid.UUID = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------
    unit_type: str = Column(
        String(64),
        nullable=False,
        comment="Asset category (AMBULANCE, FIRE_TRUCK, HELICOPTER, DRONE, …)",
    )
    call_sign: str = Column(
        String(32),
        unique=True,
        nullable=False,
        comment="Unique radio call sign / asset identifier",
    )

    # ------------------------------------------------------------------
    # Live GPS position
    # ------------------------------------------------------------------
    current_loc = Column(
        Geography(geometry_type="POINT", srid=4326),
        nullable=True,
        comment="Real-time GPS position of the unit. Updated by the unit's telemetry feed.",
    )

    # ------------------------------------------------------------------
    # Operational state
    # ------------------------------------------------------------------
    availability_status: str = Column(
        String(32),
        nullable=False,
        default=UnitStatus.AVAILABLE.value,
        comment="available | deployed | en_route | offline",
    )
    capacity: dict[str, Any] | None = Column(
        JSONB,
        comment="Structured capacity descriptor (personnel, equipment, range)",
    )

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------
    updated_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        comment="Last telemetry update — staleness indicator",
    )

    # ------------------------------------------------------------------
    # Table-level constraints & indexes
    # ------------------------------------------------------------------
    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('available', 'deployed', 'en_route', 'offline')",
            name="ck_resource_unit_status",
        ),
        Index("ix_resource_units_location", "current_loc", postgresql_using="gist"),
        Index("ix_resource_units_status", "availability_status"),
    )

    def __repr__(self) -> str:
        return (
            f"<ResourceUnit {self.call_sign} ({self.unit_type}) "
            f"— {self.availability_status}>"
        )
