"""
Resource Allocation Agent — Tactician
=====================================
Vertex AI ADK Agent that performs Resource-to-Risk mapping and 
ethical prioritization for crisis incidents.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2.functions import ST_DWithin

from backend.adk.agents import LlmAgent
from backend.models.incident import Incident, ResourceUnit
from backend.models.trace import AgentStep

logger = logging.getLogger(__name__)


class AllocationPlan(BaseModel):
    """
    Schema for Gemini 1.5 Flash to output resource allocation plans.
    """
    assigned_resource_ids: list[str] = Field(..., description="List of UUIDs for the assigned ResourceUnits.")
    priority_level: Literal['High', 'Medium', 'Low'] = Field(..., description="Priority level of the incident.")
    deployment_strategy: str = Field(..., description="High-level strategy (e.g., 'Containment', 'Evacuation', 'Search and Rescue').")
    justification: str = Field(..., description="Ethical trade-offs and rationale for why these units were chosen, factoring in resource scarcity and spread velocity.")


class TacticianAgent(LlmAgent):
    """
    Tactician Resource Allocation Agent.
    """

    def __init__(self) -> None:
        # Use Flash for speed; optimization is a fast reasoning task
        super().__init__(model_name="gemini-2.0-flash")

    async def run(
        self,
        incident_id: uuid.UUID,
        trace_id: uuid.UUID,
        session: AsyncSession
    ) -> None:
        """
        Entry-point called by the ADK graph runner after Oracle.
        
        1. Fetch active verified Incident and its predicted evolution.
        2. Fetch ResourceUnit records within a 5km radius.
        3. Extract an AllocationPlan with ethical justification.
        4. Update Incident.tactical_plan JSONB column.
        5. Log deep reasoning to AgentStep.
        """
        start_time = time.monotonic()
        
        try:
            # 1. Fetch Incident
            incident = await session.get(Incident, incident_id)
            if not incident:
                raise ValueError(f"Incident {incident_id} not found.")

            if not incident.is_active:
                logger.info(f"Incident {incident_id} is inactive; Tactician skipping.")
                return

            # 2. Fetch Resources within 5km (5000m)
            # We filter for available units to ensure we don't double-book, 
            # though the LLM could theoretically recommend re-routing.
            # We'll fetch all units so the LLM knows what exists, but mark availability.
            resources_query = select(ResourceUnit).where(
                ST_DWithin(ResourceUnit.current_loc, incident.location, 5000.0)
            )
            resources_result = await session.execute(resources_query)
            resources = list(resources_result.scalars().all())
            
            resource_data = []
            for r in resources:
                resource_data.append({
                    "id": str(r.id),
                    "type": r.unit_type,
                    "call_sign": r.call_sign,
                    "status": r.availability_status,
                    "capacity": r.capacity
                })

            # 3. Extract AllocationPlan
            evolution_ctx = incident.predicted_evolution or {}
            
            prompt = (
                f"Act as a tactical emergency response coordinator. Perform a Resource-to-Risk Mapping for this crisis.\n\n"
                f"Incident: {incident.title} (Type: {incident.event_type}, Severity: {incident.severity}/5)\n"
                f"Predicted Evolution: {evolution_ctx}\n\n"
                f"Available Resources (Within 5km):\n"
                f"{resource_data}\n\n"
                f"Provide an AllocationPlan. Explicitly justify your ethical trade-offs if there is a shortage of units, "
                f"considering population impact, spread velocity, and resource scarcity."
            )
            
            extracted, thought_process = await self.generate_structured(prompt, AllocationPlan)
            
            # 4. Update Incident tactical plan
            plan_payload = extracted.model_dump()
            plan_payload["allocation_run_at"] = time.time()
            incident.tactical_plan = plan_payload
            
            # (Future functionality: optionally update ResourceUnit.availability_status = 'deployed')
            
            # 5. Log to AgentStep
            latency_ms = int((time.monotonic() - start_time) * 1000)
            
            agent_step = AgentStep(
                trace_id=trace_id,
                step_index=3,
                agent_name="tactician",
                input_payload={"incident_id": str(incident_id), "available_resources": len(resources)},
                output_payload={"priority": extracted.priority_level, "assigned_count": len(extracted.assigned_resource_ids)},
                llm_prompt=prompt,
                llm_response=str(extracted.model_dump()),
                thought_process=thought_process,
                latency_ms=latency_ms
            )
            session.add(agent_step)
            
            await session.commit()
            logger.info(f"Tactician allocation complete for incident {incident_id}. Strategy: {extracted.deployment_strategy}")

        except Exception as e:
            logger.error(f"Tactician agent failed: {e}")
            await session.rollback()
            await self._log_trace_error(session, trace_id, incident_id, str(e), start_time)

    async def _log_trace_error(
        self, session: AsyncSession, trace_id: uuid.UUID, incident_id: uuid.UUID, error_msg: str, start_time: float
    ) -> None:
        """Fallback to log failures in the trace."""
        latency_ms = int((time.monotonic() - start_time) * 1000)
        step = AgentStep(
            trace_id=trace_id,
            step_index=3,
            agent_name="tactician",
            input_payload={"incident_id": str(incident_id)},
            error=error_msg,
            latency_ms=latency_ms
        )
        session.add(step)
        await session.commit()
