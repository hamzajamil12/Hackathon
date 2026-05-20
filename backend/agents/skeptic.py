"""
Truth Verification Agent — Skeptic
==================================
Vertex AI ADK Agent that evaluates the credibility and consensus of an Incident 
based on all its associated SignalStaging records.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.adk.agents import LlmAgent
from backend.models.incident import Incident, SignalStaging
from backend.models.trace import AgentStep, AuditTrace
from backend.services.external_apis import get_weather_data

logger = logging.getLogger(__name__)


class VerificationResult(BaseModel):
    """
    Schema for Gemini 1.5 Flash to output truth-verification results.
    """
    is_verified: bool = Field(..., description="True if the incident is highly credible.")
    confidence_adjustment: float = Field(..., description="Float between -1.0 and 1.0 to adjust incident confidence.")
    new_status: Literal['active', 'verifying', 'false_positive'] = Field(..., description="The proposed lifecycle status of the incident.")
    rationale: str = Field(..., description="Detailed explanation of the reasoning.")


class SkepticAgent(LlmAgent):
    """
    Truth Verification Agent.
    """

    async def run(
        self,
        incident_id: uuid.UUID,
        trace_id: uuid.UUID,
        session: AsyncSession
    ) -> None:
        """
        Entry-point called by the ADK graph runner after Ingestor.
        
        1. Fetch Incident and associated signals.
        2. Ask LLM to evaluate credibility and consensus.
        3. Adjust confidence_score and active state.
        4. Log deep reasoning to AgentStep.
        """
        start_time = time.monotonic()
        
        try:
            # 1. Fetch Incident and all associated signals
            # Use selectinload to get signals if there was a relationship, 
            # but we can also just query SignalStaging where incident_id matches.
            incident = await session.get(Incident, incident_id)
            if not incident:
                raise ValueError(f"Incident {incident_id} not found.")

            signals_query = select(SignalStaging).where(SignalStaging.incident_id == incident_id)
            signals_result = await session.execute(signals_query)
            signals = list(signals_result.scalars().all())
            
            # Prepare data for the LLM
            signals_data = []
            for s in signals:
                signals_data.append({
                    "source_type": s.source_type,
                    "raw_data": s.raw_data
                })
            
            # Fetch weather data if relevant (Flood/Storm)
            weather_report = ""
            if incident.event_type in ["FLOOD", "STORM"]:
                # Extract coordinates from Geography(Point)
                geo_query = select(func.ST_AsGeoJSON(incident.location).label("geojson"))
                geo_res = await session.execute(geo_query)
                geo_json_str = geo_res.scalar_one()
                
                import json
                coords = json.loads(geo_json_str)["coordinates"]
                lon, lat = coords[0], coords[1]
                
                weather_data = await get_weather_data(lat, lon)
                if weather_data.get("temperature") is not None:
                    weather_report = (
                        f"\n\nREAL-TIME WEATHER DATA (from Open-Meteo):\n"
                        f"- Precipitation: {weather_data['precipitation']} mm\n"
                        f"- Wind Speed: {weather_data['wind_speed']} km/h\n"
                        f"- Temperature: {weather_data['temperature']} °C\n"
                        f"NOTE: Cross-referencing with Open-Meteo real-time data."
                    )
            
            # 2. Extract VerificationResult with Gemini 1.5 Flash
            prompt = (
                f"Evaluate the credibility of the following {incident.event_type} incident.\n"
                f"Title: {incident.title}\n"
                f"Current Confidence: {incident.confidence_score}\n"
                f"{weather_report}\n\n"
                f"Associated Signals ({len(signals_data)} total):\n"
                f"{signals_data}\n\n"
                f"Determine if the incident is verified, how much the confidence should be adjusted "
                f"(from -1.0 to 1.0), what its new status should be ('active', 'verifying', or 'false_positive'), "
                f"and provide a detailed rationale based on source consensus and credibility."
            )
            
            extracted, thought_process = await self.generate_structured(prompt, VerificationResult)
            
            # 3. Update Incident based on VerificationResult
            old_confidence = incident.confidence_score
            new_confidence = old_confidence + extracted.confidence_adjustment
            
            # Clamp between 0.0 and 1.0
            incident.confidence_score = max(0.0, min(1.0, new_confidence))
            
            # Map new_status to the existing `is_active` DB column
            if extracted.new_status == "false_positive":
                incident.is_active = False
            elif extracted.new_status == "active":
                incident.is_active = True
                
            confidence_delta = incident.confidence_score - old_confidence
            
            # 4. Log to AgentStep
            latency_ms = int((time.monotonic() - start_time) * 1000)
            
            agent_step = AgentStep(
                trace_id=trace_id,
                step_index=1,
                agent_name="skeptic",
                input_payload={"incident_id": str(incident_id), "signal_count": len(signals)},
                output_payload={"is_verified": extracted.is_verified, "new_status": extracted.new_status},
                llm_prompt=prompt,
                llm_response=str(extracted.model_dump()),
                thought_process=thought_process,
                confidence_before=old_confidence,
                confidence_after=incident.confidence_score,
                confidence_delta=confidence_delta,
                latency_ms=latency_ms
            )
            session.add(agent_step)
            
            await session.commit()
            msg = f"Skeptic evaluation complete for incident {incident_id}. Verified: {extracted.is_verified}"
            if weather_report:
                msg += " | Cross-referencing with Open-Meteo real-time data."
            logger.info(msg)

        except Exception as e:
            logger.error(f"Skeptic agent failed: {e}")
            # Maintain strict transactional integrity: catch error, leave verifying, log trace
            await session.rollback()
            
            # Use a fresh transaction to just log the failure
            await self._log_trace_error(session, trace_id, incident_id, str(e), start_time)

    async def _log_trace_error(
        self, session: AsyncSession, trace_id: uuid.UUID, incident_id: uuid.UUID, error_msg: str, start_time: float
    ) -> None:
        """Fallback to log failures in the trace."""
        latency_ms = int((time.monotonic() - start_time) * 1000)
        step = AgentStep(
            trace_id=trace_id,
            step_index=1,
            agent_name="skeptic",
            input_payload={"incident_id": str(incident_id)},
            error=error_msg,
            latency_ms=latency_ms
        )
        session.add(step)
        await session.commit()
