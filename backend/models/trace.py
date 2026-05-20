"""
Antigravity Audit-Trace ORM Models
-------------------------------------
SQLAlchemy models for the immutable decision-trace log produced by
the CIRO agent pipeline.

Every pipeline execution writes:
  1. One AuditTrace  — high-level container for a reasoning session
  2. N AgentStep rows — one per agent "thought", in execution order

Design notes:
  - AuditTrace.summary_metrics (JSONB) stores aggregate KPIs computed after
    the pipeline completes (total_latency_ms, agents_invoked, final_confidence)
    so dashboards can query them without aggregating AgentStep rows.
  - AgentStep.thought_process (JSONB) is the structured reasoning payload
    emitted by the Vertex ADK agent — maps directly to the ADK trace format.
  - AgentStep.confidence_delta tracks how much the agent changed the
    cumulative confidence score, enabling trust-drift visualisation.
  - All columns that could contain PII are nullable so redaction (GDPR)
    can null them out without deleting the structural shell of the record.

Tables:
  - audit_traces : Top-level pipeline run records
  - agent_steps  : Per-agent step log with reasoning trace and LLM I/O
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from backend.db.base import Base


# ===========================================================================
# Enumerations
# ===========================================================================

class TraceStatus(str, enum.Enum):
    RUNNING   = "running"
    COMPLETED = "completed"
    FAILED    = "failed"
    CANCELLED = "cancelled"


class AgentName(str, enum.Enum):
    INGESTOR  = "ingestor"
    SKEPTIC   = "skeptic"
    ORACLE    = "oracle"
    TACTICIAN = "tactician"
    GRAPH     = "graph"       # orchestration-level steps


# ===========================================================================
# AuditTrace  — one record per pipeline run (reasoning session)
# ===========================================================================

class AuditTrace(Base):
    """
    High-level container for a single CIRO agentic reasoning session.

    Lifecycle
    ---------
    1. Row is inserted with status='running' when the pipeline starts.
    2. Each agent writes its AgentStep row as it executes.
    3. Row is updated to status='completed' (or 'failed') when the graph exits.
    4. summary_metrics is populated post-run by aggregating AgentStep data.

    Redaction
    ---------
    Setting redacted=True + nullifying llm_prompt/llm_response in all child
    AgentStep rows satisfies GDPR right-to-erasure for PII that may appear in
    LLM I/O, without destroying the structural audit trail.
    """

    __tablename__ = "audit_traces"

    # ------------------------------------------------------------------
    # Primary key
    # ------------------------------------------------------------------
    id: uuid.UUID = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Trace ID — returned to API callers as the pipeline run handle",
    )

    # ------------------------------------------------------------------
    # Linkage to domain entities
    # ------------------------------------------------------------------
    incident_id: uuid.UUID | None = Column(
        UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="The incident this pipeline run was triggered by or produced",
    )
    signal_id: uuid.UUID | None = Column(
        UUID(as_uuid=True),
        ForeignKey("signals_staging.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="The raw signal that initiated this reasoning session",
    )

    # ------------------------------------------------------------------
    # Status & timing
    # ------------------------------------------------------------------
    status: str = Column(
        String(32),
        nullable=False,
        default=TraceStatus.RUNNING.value,
        comment="running | completed | failed | cancelled",
    )
    pipeline_run_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Wall-clock timestamp when the pipeline graph was invoked",
    )
    completed_at: datetime | None = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="Wall-clock timestamp when the pipeline graph exited (any status)",
    )

    # ------------------------------------------------------------------
    # Aggregate metrics (populated post-run, avoids GROUP BY on hot reads)
    # ------------------------------------------------------------------
    summary_metrics: dict[str, Any] | None = Column(
        JSONB,
        comment=(
            "Post-run aggregate KPIs. "
            "Schema: {total_latency_ms, agents_invoked, final_confidence, "
            "scenario_count, plan_generated: bool}"
        ),
    )

    # ------------------------------------------------------------------
    # Data-governance
    # ------------------------------------------------------------------
    redacted: bool = Column(
        Boolean,
        nullable=False,
        default=False,
        comment="True when PII has been scrubbed from this trace and its child steps",
    )
    metadata_: dict[str, Any] | None = Column(
        "metadata",
        JSONB,
        comment="Arbitrary extensibility bag (e.g. triggering user, API version)",
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------
    incident: "Incident | None" = relationship(  # type: ignore[name-defined]
        "Incident",
        back_populates="audit_traces",
        lazy="select",
    )
    steps: list["AgentStep"] = relationship(
        "AgentStep",
        back_populates="trace",
        order_by="AgentStep.step_index",
        cascade="all, delete-orphan",
        lazy="select",
    )

    # ------------------------------------------------------------------
    # Table-level constraints & indexes
    # ------------------------------------------------------------------
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'completed', 'failed', 'cancelled')",
            name="ck_audit_trace_status",
        ),
        # Partial index for monitoring in-flight runs
        Index(
            "ix_audit_traces_running",
            "status",
            postgresql_where="status = 'running'",
        ),
        Index("ix_audit_traces_run_at", "pipeline_run_at"),
    )

    def __repr__(self) -> str:
        return f"<AuditTrace id={self.id} status={self.status}>"


# ===========================================================================
# AgentStep  — one row per agent "thought" within a pipeline run
# ===========================================================================

class AgentStep(Base):
    """
    Granular record of a single agent's execution within a pipeline run.

    Key columns
    -----------
    thought_process : JSONB
        Structured reasoning payload produced by the Vertex ADK agent.
        Mirrors the ADK trace format::

            {
                "reasoning_steps": [...],
                "tool_calls": [...],
                "citations": [...],
                "intermediate_outputs": {...}
            }

    confidence_delta : float
        Change in the cumulative confidence score this agent contributed.
        Positive = agent increased certainty; negative = agent flagged doubt.
        Enables time-series visualisation of trust drift across the pipeline.

    input_payload / output_payload : JSONB
        The complete typed dictionaries passed in and returned by the agent's
        `run()` method (CrisisSignal, VerifiedSignal, SimulationResult, …).
    """

    __tablename__ = "agent_steps"

    # ------------------------------------------------------------------
    # Primary key
    # ------------------------------------------------------------------
    id: uuid.UUID = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # ------------------------------------------------------------------
    # Parent trace linkage
    # ------------------------------------------------------------------
    trace_id: uuid.UUID = Column(
        UUID(as_uuid=True),
        ForeignKey("audit_traces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_index: int = Column(
        SmallInteger,
        nullable=False,
        comment="0-based execution order within the parent trace",
    )

    # ------------------------------------------------------------------
    # Agent identity
    # ------------------------------------------------------------------
    agent_name: str = Column(
        String(64),
        nullable=False,
        comment="Agent identifier — see AgentName enum",
    )

    # ------------------------------------------------------------------
    # Structured reasoning trace (ADK format)
    # ------------------------------------------------------------------
    thought_process: dict[str, Any] | None = Column(
        JSONB,
        comment=(
            "Full ADK reasoning trace for this step. "
            "Includes reasoning_steps, tool_calls, citations, "
            "and intermediate_outputs."
        ),
    )

    # ------------------------------------------------------------------
    # Agent I/O
    # ------------------------------------------------------------------
    input_payload: dict[str, Any] | None = Column(
        JSONB,
        comment="Typed input dict passed into the agent's run() method",
    )
    output_payload: dict[str, Any] | None = Column(
        JSONB,
        comment="Typed output dict returned by the agent's run() method",
    )

    # ------------------------------------------------------------------
    # LLM audit fields  (nullable for redaction compliance)
    # ------------------------------------------------------------------
    llm_prompt: str | None = Column(
        Text,
        comment="Full prompt submitted to Gemini — nullified on redaction",
    )
    llm_response: str | None = Column(
        Text,
        comment="Raw model completion — nullified on redaction",
    )
    tool_calls: dict[str, Any] | None = Column(
        JSONB,
        comment="ADK tool-call log: [{tool_name, args, result, latency_ms}]",
    )

    # ------------------------------------------------------------------
    # Confidence tracking
    # ------------------------------------------------------------------
    confidence_before: float | None = Column(
        Float,
        comment="Cumulative pipeline confidence score entering this step [0.0–1.0]",
    )
    confidence_after: float | None = Column(
        Float,
        comment="Cumulative pipeline confidence score leaving this step [0.0–1.0]",
    )
    confidence_delta: float | None = Column(
        Float,
        comment=(
            "confidence_after − confidence_before. "
            "Negative values indicate the agent introduced doubt."
        ),
    )

    # ------------------------------------------------------------------
    # Performance
    # ------------------------------------------------------------------
    latency_ms: int | None = Column(
        Integer,
        comment="Wall-clock agent execution time in milliseconds",
    )

    # ------------------------------------------------------------------
    # Error capture
    # ------------------------------------------------------------------
    error: str | None = Column(
        Text,
        comment="Exception class + message if this step raised an unhandled error",
    )

    # ------------------------------------------------------------------
    # Timestamp
    # ------------------------------------------------------------------
    created_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------
    trace: "AuditTrace" = relationship(
        "AuditTrace",
        back_populates="steps",
        lazy="select",
    )

    # ------------------------------------------------------------------
    # Table-level constraints & indexes
    # ------------------------------------------------------------------
    __table_args__ = (
        CheckConstraint(
            "confidence_before IS NULL OR confidence_before BETWEEN 0.0 AND 1.0",
            name="ck_agent_step_confidence_before",
        ),
        CheckConstraint(
            "confidence_after IS NULL OR confidence_after BETWEEN 0.0 AND 1.0",
            name="ck_agent_step_confidence_after",
        ),
        # Composite index used by the traces API to page through steps
        Index("ix_agent_steps_trace_idx", "trace_id", "step_index"),
        # Index for per-agent analytics queries
        Index("ix_agent_steps_agent_name", "agent_name"),
    )

    def __repr__(self) -> str:
        return (
            f"<AgentStep trace={self.trace_id} "
            f"[{self.step_index}] agent={self.agent_name} "
            f"Δconf={self.confidence_delta}>"
        )
