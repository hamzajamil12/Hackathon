import logging
import uuid
import time
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.incident import Incident, ResourceUnit
from backend.models.trace import AgentStep

logger = logging.getLogger(__name__)

async def execute_tactical_plan(incident_id: uuid.UUID, trace_id: uuid.UUID, session: AsyncSession) -> None:
    """
    Simulates the execution of the Tactician's deployment plan.
    - Updates resource statuses to 'en_route'.
    - Logs an AgentStep for the simulation execution.
    """
    start_time = time.monotonic()
    
    try:
        incident = await session.get(Incident, incident_id)
        if not incident or not incident.tactical_plan:
            logger.info(f"Simulation skipped: No tactical plan for incident {incident_id}")
            return
            
        plan = incident.tactical_plan
        assigned_ids = plan.get("assigned_resource_ids", [])
        
        updated_count = 0
        if assigned_ids:
            # We need to convert string UUIDs to uuid.UUID objects
            uuid_list = [uuid.UUID(uid) if isinstance(uid, str) else uid for uid in assigned_ids]
            
            # Query and update resources
            query = select(ResourceUnit).where(ResourceUnit.id.in_(uuid_list))
            result = await session.execute(query)
            resources = result.scalars().all()
            
            for resource in resources:
                resource.availability_status = "en_route"
                updated_count += 1
                
        latency_ms = int((time.monotonic() - start_time) * 1000)
        
        # Log to AgentStep
        step = AgentStep(
            trace_id=trace_id,
            step_index=4,  # Tactician is 3
            agent_name="simulator",
            input_payload={"incident_id": str(incident_id), "assigned_ids": assigned_ids},
            output_payload={"action": f"Simulation executed. {updated_count} units en_route."},
            thought_process={
                "reasoning_steps": [{"step": "Simulate dispatch", "detail": f"Dispatched {updated_count} resources."}]
            },
            latency_ms=latency_ms
        )
        session.add(step)
        
        await session.commit()
        logger.info(f"Simulation executed for incident {incident_id}. {updated_count} resources deployed.")
        
    except Exception as e:
        logger.error(f"Simulator failed: {e}")
        await session.rollback()
        # Fallback error step
        latency_ms = int((time.monotonic() - start_time) * 1000)
        step = AgentStep(
            trace_id=trace_id,
            step_index=4,
            agent_name="simulator",
            input_payload={"incident_id": str(incident_id)},
            error=str(e),
            latency_ms=latency_ms
        )
        session.add(step)
        await session.commit()
