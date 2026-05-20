"""
Signals API Router
==================
Endpoints for raw signal ingestion.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.graph import run_crisis_pipeline
from backend.db.session import get_session
from backend.models.incident import SignalStaging
from backend.models.trace import AuditTrace
from backend.schemas.pydantic_models import SignalAckResponse, SignalCreate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/signals", tags=["Signals"])

@router.post(
    "/ingest",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SignalAckResponse,
    summary="Ingest a raw crisis signal",
    description="Accepts raw unstructured data from an external source, writes it to the staging table, and asynchronously triggers the Ingestor ADK Agent.",
)
async def ingest_signal(
    signal_in: SignalCreate,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session)
) -> SignalAckResponse:
    """
    Ingest a new raw signal.
    """
    # 1. Create the AuditTrace for this reasoning session
    trace = AuditTrace(
        status="running",
        redacted=False,
    )
    session.add(trace)
    await session.flush()  # to generate trace.id

    # 2. Extract location if available
    loc_wkt = None
    if signal_in.location:
        loc_wkt = signal_in.location.as_wkt
        
    # 3. Create the SignalStaging record
    signal = SignalStaging(
        source_type=signal_in.source_type,
        raw_data=signal_in.raw_data,
        location=loc_wkt,
        received_at=signal_in.received_at,  # SQLAlchemy defaults to NOW() if None
        processed=False,
        trace_id=trace.id
    )
    session.add(signal)
    await session.flush()  # to generate signal.id
    
    trace.signal_id = signal.id

    # Commit so the background task can query the DB
    await session.commit()
    
    logger.info(f"Accepted signal {signal.id} from {signal.source_type}. Trace ID: {trace.id}")

    # 4. Trigger the Orchestrator Pipeline in the background
    background_tasks.add_task(run_crisis_pipeline, signal.id, trace.id)

    # 5. Return 202 Accepted
    return SignalAckResponse(
        trace_id=trace.id,
        signal_id=signal.id,
        status="queued",
        message="Signal queued for LLM extraction."
    )



