"""
ADK Agent Orchestration Graph
=============================
Defines the pipeline execution flow for the AI agents.
"""

import logging
import uuid

from backend.agents.ingestor import IngestorAgent
from backend.agents.skeptic import SkepticAgent
from backend.agents.oracle import OracleAgent
from backend.agents.tactician import TacticianAgent
from backend.services.simulator import execute_tactical_plan
from backend.db.session import AsyncSessionLocal
from backend.models.incident import SignalStaging
from backend.models.trace import AuditTrace

logger = logging.getLogger(__name__)


async def run_crisis_pipeline(signal_id: uuid.UUID, trace_id: uuid.UUID) -> None:
    """
    Main orchestration loop for the Crisis Intelligence pipeline.
    
    1. Runs the Ingestor Agent to extract and merge the signal.
    2. Runs the Skeptic Agent on the resulting incident to verify credibility.
    """
    logger.info(f"Starting crisis pipeline for signal {signal_id} (Trace: {trace_id})")
    
    try:
        async with AsyncSessionLocal() as session:
            # Step 1: Ingestor Agent
            ingestor = IngestorAgent()
            incident_id = await ingestor.run(signal_id=signal_id, trace_id=trace_id, session=session)
            
            if not incident_id:
                logger.warning(f"Ingestor pipeline halted: No incident produced for signal {signal_id}")
                await _update_trace_status(session, trace_id, "completed")
                return
                
            # Step 2: Skeptic Agent
            skeptic = SkepticAgent()
            await skeptic.run(incident_id=incident_id, trace_id=trace_id, session=session)
            
            # Step 3: Oracle Agent
            # Only run if Skeptic left the incident as active
            from backend.models.incident import Incident
            incident = await session.get(Incident, incident_id)
            
            if incident and incident.is_active:
                oracle = OracleAgent()
                await oracle.run(incident_id=incident_id, trace_id=trace_id, session=session)
                
                # Step 4: Tactician Agent
                tactician = TacticianAgent()
                await tactician.run(incident_id=incident_id, trace_id=trace_id, session=session)
                
                # Step 5: Simulator (Execute Tactician Plan)
                await execute_tactical_plan(incident_id=incident_id, trace_id=trace_id, session=session)
            else:
                logger.info(f"Oracle and Tactician skipped: Incident {incident_id} flagged false_positive or inactive.")
            
            await _update_trace_status(session, trace_id, "completed")
            logger.info(f"Crisis pipeline completed for signal {signal_id}")
            
    except Exception as e:
        logger.error(f"Pipeline crashed for signal {signal_id}: {e}")
        # Make sure trace status is marked failed
        try:
            async with AsyncSessionLocal() as session:
                await _update_trace_status(session, trace_id, "failed")
        except Exception:
            pass


async def _update_trace_status(session, trace_id: uuid.UUID, status: str) -> None:
    """Helper to update the final trace status."""
    trace = await session.get(AuditTrace, trace_id)
    if trace:
        trace.status = status
        await session.commit()
