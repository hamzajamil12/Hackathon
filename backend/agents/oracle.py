"""
Predictive Simulation Agent — Oracle
====================================
Vertex AI ADK Agent that generates short and medium-term scenario forecasts
using Gemini 1.5 Pro's advanced spatial reasoning capabilities.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.adk.agents import LlmAgent
from backend.models.incident import Incident
from backend.models.trace import AgentStep

logger = logging.getLogger(__name__)


class SimulationResult(BaseModel):
    """
    Schema for Gemini 1.5 Pro to output predictive propagation scenarios.
    """
    predicted_radius_expansion_meters: float = Field(..., description="Estimated radius growth of the incident in meters.")
    spread_velocity_mps: float = Field(..., description="Speed of expansion in meters per second (mps).")
    estimated_time_to_peak: int = Field(..., description="Time in minutes until the incident reaches its peak severity/spread.")
    future_polygon_geojson: dict[str, Any] = Field(..., description="GeoJSON Polygon representation of the predicted future impact zone.")
    rationale: str = Field(..., description="Detailed explanation of the predictive model, factoring in weather, terrain, and incident type.")


class OracleAgent(LlmAgent):
    """
    Predictive Simulation Agent.
    """

    def __init__(self) -> None:
        # Initialize specifically with Gemini Pro for complex reasoning
        super().__init__(model_name="gemini-2.0-flash")

    async def run(
        self,
        incident_id: uuid.UUID,
        trace_id: uuid.UUID,
        session: AsyncSession
    ) -> None:
        """
        Entry-point called by the ADK graph runner after Skeptic.
        
        1. Fetch active verified Incident.
        2. Ask LLM to predict propagation and spread velocity.
        3. Update Incident.predicted_evolution JSONB column.
        4. Log deep reasoning to AgentStep.
        """
        start_time = time.monotonic()
        
        try:
            # 1. Fetch Incident
            incident = await session.get(Incident, incident_id)
            if not incident:
                raise ValueError(f"Incident {incident_id} not found.")

            if not incident.is_active:
                logger.info(f"Incident {incident_id} is not active; Oracle skipping prediction.")
                return

            # Fetch existing location for context (approximate for prompt)
            from backend.api.proximity import _extract_geo_point_from_wkb
            from sqlalchemy import select
            
            loc_str = None
            if incident.location is not None:
                loc_geojson_result = await session.execute(
                    select(incident.location.ST_AsGeoJSON().label("loc_json"))
                )
                loc_str = loc_geojson_result.scalar_one_or_none()
                
            geo = _extract_geo_point_from_wkb(loc_str)
            coords_str = f"Lat: {geo.lat}, Lon: {geo.lon}" if geo else "Unknown"

            # 2. Extract SimulationResult with Gemini 1.5 Pro
            prompt = (
                f"Act as a geospatial propagation expert. Simulate the predictive evolution for the following active incident.\n"
                f"Type: {incident.event_type}\n"
                f"Severity: {incident.severity} / 5\n"
                f"Epicenter: {coords_str}\n"
                f"Title: {incident.title}\n\n"
                f"Estimate the physical spread vector. Calculate the predicted_radius_expansion_meters, "
                f"spread_velocity_mps, and estimated_time_to_peak (in minutes). "
                f"Generate a valid GeoJSON Polygon for future_polygon_geojson representing the expected impact zone. "
                f"Finally, provide a deeply detailed rationale explaining the variables you considered (e.g., wind speed for fire, drainage for floods, urban density, etc.)."
            )
            
            extracted, thought_process = await self.generate_structured(prompt, SimulationResult)
            
            # 3. Update Incident predicted evolution
            evolution_payload = extracted.model_dump()
            evolution_payload["simulation_run_at"] = time.time()
            incident.predicted_evolution = evolution_payload
            
            # 4. Log to AgentStep
            latency_ms = int((time.monotonic() - start_time) * 1000)
            
            agent_step = AgentStep(
                trace_id=trace_id,
                step_index=2,
                agent_name="oracle",
                input_payload={"incident_id": str(incident_id), "current_severity": incident.severity},
                output_payload={"spread_velocity_mps": extracted.spread_velocity_mps, "time_to_peak": extracted.estimated_time_to_peak},
                llm_prompt=prompt,
                llm_response=str(extracted.model_dump()),
                thought_process=thought_process,
                confidence_before=incident.confidence_score,
                confidence_after=incident.confidence_score,
                confidence_delta=0.0,
                latency_ms=latency_ms
            )
            session.add(agent_step)
            
            await session.commit()
            logger.info(f"Oracle prediction complete for incident {incident_id}. Spread Velocity: {extracted.spread_velocity_mps} m/s")

        except Exception as e:
            logger.error(f"Oracle agent failed: {e}")
            await session.rollback()
            await self._log_trace_error(session, trace_id, incident_id, str(e), start_time)

    async def _log_trace_error(
        self, session: AsyncSession, trace_id: uuid.UUID, incident_id: uuid.UUID, error_msg: str, start_time: float
    ) -> None:
        """Fallback to log failures in the trace."""
        latency_ms = int((time.monotonic() - start_time) * 1000)
        step = AgentStep(
            trace_id=trace_id,
            step_index=2,
            agent_name="oracle",
            input_payload={"incident_id": str(incident_id)},
            error=error_msg,
            latency_ms=latency_ms
        )
        session.add(step)
        await session.commit()
