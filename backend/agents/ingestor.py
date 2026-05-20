"""
Signal Fusion Agent — Ingestor
================================
Vertex AI ADK Agent that fetches a raw signal from `signals_staging`, uses 
Gemini 1.5 Flash to extract structured JSON data, and merges it into an existing 
`Incident` (5km deduplication) or creates a new one.

It writes a full Antigravity trace (AuditTrace + AgentStep) for visibility.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2.functions import ST_DWithin

from backend.adk.agents import LlmAgent
from backend.models.incident import Incident, SignalStaging
from backend.models.trace import AgentStep, AuditTrace
from backend.schemas.pydantic_models import GeoPoint

logger = logging.getLogger(__name__)


class ExtractedSignal(BaseModel):
    """
    Schema for Gemini 1.5 Flash to extract data from the raw signal.
    Optimised for low-cost JSON parsing.
    """
    event_type: str = Field(..., description="E.g., FLOOD, FIRE, EARTHQUAKE, CIVIL, UNKNOWN")
    severity_score: float = Field(..., description="Severity or confidence from 0.0 to 1.0")
    lat: float | None = Field(None, description="Extracted latitude (if any)")
    lon: float | None = Field(None, description="Extracted longitude (if any)")
    title: str = Field(..., description="Short, human-readable title of the event")


class IngestorAgent(LlmAgent):
    """
    Signal Fusion Agent.
    """

    async def run(
        self, 
        signal_id: uuid.UUID, 
        trace_id: uuid.UUID, 
        session: AsyncSession
    ) -> uuid.UUID | None:
        """
        Entry-point called asynchronously by the FastAPI background task.
        
        1. Fetches raw signal from DB.
        2. Calls Gemini 1.5 Flash for structured extraction.
        3. 5km spatial deduplication against active incidents.
        4. Writes Incident and AgentStep (Antigravity trace).
        """
        start_time = time.monotonic()
        
        # 1. Fetch raw signal
        signal = await session.get(SignalStaging, signal_id)
        if not signal:
            logger.error(f"Signal {signal_id} not found.")
            return None

        # 2. Extract with Gemini 1.5 Flash
        prompt = (
            f"You are an emergency signal parser for an AI crisis response system in Pakistan. "
            f"Analyze the following raw emergency signal data:\n\n"
            f"{signal.raw_data}\n\n"
            f"IMPORTANT INSTRUCTIONS:\n"
            f"- The signal may be in English, Urdu (Roman script), or a mix (code-switching).\n"
            f"- Examples of informal/noisy language to handle:\n"
            f"  * 'G-10 mein pani bhar gaya hai, gaariyan phans gayi hain' (Flood in G-10)\n"
            f"  * 'George Town flooding for 30 mins' (Flood)\n"
            f"  * 'aag lag gayi factory mein, bohot dhuan' (Fire at factory)\n"
            f"- Extract the event_type (FLOOD/FIRE/EARTHQUAKE/CIVIL/HURRICANE/CHEMICAL/PANDEMIC/UNKNOWN)\n"
            f"- Extract severity as 0.0-1.0 (0=no risk, 1.0=catastrophic)\n"
            f"- Extract a short English title\n"
            f"- Extract lat/lon coordinates if mentioned or inferable from Pakistani city names\n"
            f"  (e.g., G-10 Islamabad ≈ lat:33.6844, lon:72.9917)\n"
        )
        
        try:
            extracted, thought_process = await self.generate_structured(prompt, ExtractedSignal)
            confidence = extracted.severity_score
            
            # Map the 0.0-1.0 severity_score to a 1-5 severity integer for the DB
            mapped_severity = max(1, min(5, int(round(extracted.severity_score * 5))))
            
        except Exception as e:
            logger.error(f"LLM extraction failed: {e}")
            await self._log_trace_error(session, trace_id, signal_id, str(e), start_time)
            return None

        # If LLM didn't find coords, fallback to signal.location
        from backend.api.proximity import _extract_geo_point_from_wkb
        
        fallback_geo = None
        if signal.location is not None:
            loc_geojson_result = await session.execute(
                select(signal.location.ST_AsGeoJSON().label("loc_json"))
            )
            loc_str = loc_geojson_result.scalar_one_or_none()
            fallback_geo = _extract_geo_point_from_wkb(loc_str)
        
        lat = extracted.lat if extracted.lat is not None else (fallback_geo.lat if fallback_geo else 0.0)
        lon = extracted.lon if extracted.lon is not None else (fallback_geo.lon if fallback_geo else 0.0)
        
        from backend.api.proximity import _make_geography_point
        geo_point = _make_geography_point(lon=lon, lat=lat)

        # 3. Spatial Deduplication (5km radius)
        dedupe_query = (
            select(Incident)
            .where(
                Incident.is_active.is_(True),
                Incident.event_type == extracted.event_type,
                ST_DWithin(Incident.location, geo_point, 5000.0)
            )
            .order_by(Incident.created_at.desc())
            .limit(1)
        )
        dedupe_result = await session.execute(dedupe_query)
        existing_incident = dedupe_result.scalar_one_or_none()

        if existing_incident:
            # Merge into existing
            action_msg = f"Merged into existing {extracted.event_type} incident (ID: {existing_incident.id})"
            signal.incident_id = existing_incident.id
            signal.processed = True
            
            # Update incident confidence
            old_conf = existing_incident.confidence_score
            existing_incident.confidence_score = min(1.0, old_conf + 0.05)
            confidence_delta = existing_incident.confidence_score - old_conf
            
            incident_id = existing_incident.id
        else:
            # Create new incident
            action_msg = f"Created new {extracted.event_type} incident"
            new_incident = Incident(
                event_type=extracted.event_type,
                severity=mapped_severity,
                confidence_score=confidence,
                title=extracted.title,
                location=f"SRID=4326;POINT({lon} {lat})"
            )
            session.add(new_incident)
            await session.flush()  # to get new_incident.id
            
            signal.incident_id = new_incident.id
            signal.processed = True
            confidence_delta = confidence
            incident_id = new_incident.id

        # 4. Write Antigravity Trace
        latency_ms = int((time.monotonic() - start_time) * 1000)
        
        agent_step = AgentStep(
            trace_id=trace_id,
            step_index=0,
            agent_name="ingestor",
            input_payload={"raw_signal_id": str(signal_id)},
            output_payload={"incident_id": str(incident_id), "action": action_msg},
            llm_prompt=prompt,
            llm_response=str(extracted.model_dump()),
            thought_process=thought_process,
            confidence_before=0.0 if not existing_incident else existing_incident.confidence_score - confidence_delta,
            confidence_after=confidence if not existing_incident else existing_incident.confidence_score,
            confidence_delta=confidence_delta,
            latency_ms=latency_ms
        )
        session.add(agent_step)
        
        await session.commit()
        logger.info(f"Ingestor completed for signal {signal_id}: {action_msg}")
        return incident_id

    async def _log_trace_error(
        self, session: AsyncSession, trace_id: uuid.UUID, signal_id: uuid.UUID, error_msg: str, start_time: float
    ) -> None:
        """Fallback to log failures in the trace."""
        latency_ms = int((time.monotonic() - start_time) * 1000)
        step = AgentStep(
            trace_id=trace_id,
            step_index=0,
            agent_name="ingestor",
            input_payload={"raw_signal_id": str(signal_id)},
            error=error_msg,
            latency_ms=latency_ms
        )
        session.add(step)
        await session.commit()
