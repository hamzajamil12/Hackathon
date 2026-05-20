"""
Traces Router — Antigravity Audit-Trace Endpoints
===================================================
Exposes read-only endpoints for querying the Antigravity decision-trace log.

Every agent decision, LLM call, and tool invocation in the CIRO pipeline
is recorded as an immutable AuditTrace entry.  These endpoints allow
operators, auditors, and the mobile client's "Terminal Log" panel to
inspect the full reasoning chain for any pipeline run.

Prefix : /api/v1/traces
Tags   : ["Traces"]
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.session import get_session
from backend.models.trace import AuditTrace, AgentStep
from backend.schemas.pydantic_models import (
    AuditTraceRead,
    AuditTraceListResponse,
    AgentThoughtList,
    AgentThought,
)

router = APIRouter(prefix="/api/v1/traces", tags=["Traces"])

def _map_step_to_thought(step: AgentStep) -> AgentThought:
    """Helper to convert an ORM AgentStep into an AgentThought schema."""
    message = f"{step.agent_name.capitalize()} completed."
    if step.error:
        message = f"Error in {step.agent_name}: {step.error}"
    elif step.output_payload:
        if step.agent_name == "ingestor":
            message = step.output_payload.get("action", message)
        elif step.agent_name == "skeptic":
            verified = step.output_payload.get("is_verified", False)
            message = f"Skeptic Verification: {'Passed' if verified else 'Failed'}"
        elif step.agent_name == "oracle":
            vel = step.output_payload.get("spread_velocity_mps")
            message = f"Oracle Prediction: Spread at {vel} m/s" if vel else "Oracle Prediction Complete"
        elif step.agent_name == "tactician":
            strat = step.output_payload.get("priority")
            message = f"Tactician Plan: {strat} Priority" if strat else "Tactician Plan Complete"
        elif step.agent_name == "graph" or step.agent_name == "simulator":
            message = step.output_payload.get("action", "Simulation executed")
            
    return AgentThought(
        agent_id=step.id,
        trace_id=step.trace_id,
        step_index=step.step_index,
        agent_name=step.agent_name,
        message=message,
        internal_monologue=step.thought_process,
        confidence_score=step.confidence_after,
        confidence_delta=step.confidence_delta,
        latency_ms=step.latency_ms,
        is_error=bool(step.error),
        error_detail=step.error,
        timestamp=step.created_at
    )

# ---------------------------------------------------------------------------
# GET /{trace_id}  — retrieve a full trace by pipeline run ID
# ---------------------------------------------------------------------------

@router.get("/{trace_id}", response_model=AuditTraceRead)
async def get_trace(
    trace_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> AuditTraceRead:
    """
    Retrieve the complete Antigravity audit trace for a specific pipeline run.

    A trace contains ordered steps: signal_received → ingestor_output →
    skeptic_output → oracle_scenarios → tactician_plan → response_dispatched.

    Returns:
        AuditTrace with all intermediate agent I/O and LLM reasoning logs.
    """
    query = (
        select(AuditTrace)
        .where(AuditTrace.id == trace_id)
        .options(selectinload(AuditTrace.steps))
    )
    result = await session.execute(query)
    trace = result.scalar_one_or_none()
    
    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found")

    trace_dict = {
        "id": trace.id,
        "incident_id": trace.incident_id,
        "signal_id": trace.signal_id,
        "status": trace.status,
        "pipeline_run_at": trace.pipeline_run_at,
        "completed_at": trace.completed_at,
        "summary_metrics": trace.summary_metrics,
        "redacted": trace.redacted,
        "thoughts": [_map_step_to_thought(step) for step in sorted(trace.steps, key=lambda s: s.step_index)]
    }
    return AuditTraceRead.model_validate(trace_dict)


# ---------------------------------------------------------------------------
# GET /  — list traces with optional filters
# ---------------------------------------------------------------------------

@router.get("/", response_model=AuditTraceListResponse)
async def list_traces(
    session: AsyncSession = Depends(get_session),
    incident_id: uuid.UUID | None = Query(None, description="Filter by parent incident"),
    agent_name: str | None = Query(None, description="Filter by agent name"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> AuditTraceListResponse:
    """
    Paginated list of Antigravity traces, filterable by incident or agent.

    Useful for the mobile Terminal Log panel showing live pipeline activity.
    """
    query = select(AuditTrace)
    
    if incident_id:
        query = query.where(AuditTrace.incident_id == incident_id)
        
    if agent_name:
        # If filtering by agent name, we need to join AgentStep
        query = query.join(AgentStep).where(AgentStep.agent_name == agent_name)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar_one()

    # Get paginated items
    query = query.order_by(AuditTrace.pipeline_run_at.desc()).limit(limit).offset(offset)
    result = await session.execute(query)
    traces = result.scalars().all()
    
    items = []
    for t in traces:
        t_dict = {
            "id": t.id,
            "incident_id": t.incident_id,
            "signal_id": t.signal_id,
            "status": t.status,
            "pipeline_run_at": t.pipeline_run_at,
            "completed_at": t.completed_at,
            "summary_metrics": t.summary_metrics,
            "redacted": t.redacted,
            "thoughts": [] # Omitted for list view
        }
        items.append(AuditTraceRead.model_validate(t_dict))

    return AuditTraceListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset
    )


# ---------------------------------------------------------------------------
# GET /{trace_id}/steps  — granular step-by-step breakdown
# ---------------------------------------------------------------------------

@router.get("/{trace_id}/steps", response_model=AgentThoughtList)
async def get_trace_steps(
    trace_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> AgentThoughtList:
    """
    Return the individual agent steps within a single pipeline trace,
    including raw LLM prompt/response pairs for full auditability.
    """
    query = (
        select(AgentStep)
        .where(AgentStep.trace_id == trace_id)
        .order_by(AgentStep.step_index)
    )
    result = await session.execute(query)
    steps = result.scalars().all()
    
    thoughts = [_map_step_to_thought(step) for step in steps]
    
    return AgentThoughtList(
        trace_id=trace_id,
        thoughts=thoughts,
        total=len(thoughts)
    )


# ---------------------------------------------------------------------------
# DELETE /{trace_id}  — soft-delete / redact a trace (GDPR / data retention)
# ---------------------------------------------------------------------------

@router.delete("/{trace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def redact_trace(
    trace_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    # current_user = Depends(require_role("ADMIN")),
):
    """
    Soft-delete a trace for data-retention compliance.

    Marks the trace as redacted=True and nullifies PII fields.
    Hard deletion is handled by the DB archival job.
    """
    # Fetch trace
    trace = await session.get(AuditTrace, trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found")
        
    trace.redacted = True
    
    # Nullify PII in steps
    query = select(AgentStep).where(AgentStep.trace_id == trace_id)
    result = await session.execute(query)
    steps = result.scalars().all()
    
    for step in steps:
        step.llm_prompt = None
        step.llm_response = None
        step.input_payload = None
        step.output_payload = None
        
    await session.commit()
