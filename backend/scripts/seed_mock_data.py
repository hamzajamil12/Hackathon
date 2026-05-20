"""
CIRO Mock Data Seeder
======================
Seeds the database with realistic Pakistani city crisis data for demo/testing.
Run from the project root:
    python -m backend.scripts.seed_mock_data

Includes:
  - 6 incidents across Lahore, Karachi, Islamabad, Rawalpindi
  - ResourceUnits (ambulances, fire trucks, helicopters)
  - AuditTrace + AgentSteps for the Terminal View
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

# Bootstrap the DB connection
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from backend.db.session import AsyncSessionLocal, init_db
from backend.models.incident import Incident, ResourceUnit, SignalStaging
from backend.models.trace import AuditTrace, AgentStep


# ---------------------------------------------------------------------------
# Mock Incidents — Pakistani Cities
# ---------------------------------------------------------------------------

MOCK_INCIDENTS = [
    {
        "id": "11111111-0000-0000-0000-000000000001",
        "event_type": "FLOOD",
        "severity": 5,
        "confidence_score": 0.91,
        "title": "Flash Flood — G-10 Islamabad",
        "description": "Severe flash flooding reported. Water level rising rapidly. Vehicles stranded on main boulevard.",
        "location": "SRID=4326;POINT(72.9917 33.6844)",  # Islamabad G-10
        "is_active": True,
        "source": "SOCIAL_MEDIA",
        "tactical_plan": {
            "assigned_resource_ids": ["aaaa0001-0000-0000-0000-000000000001"],
            "priority_level": "CRITICAL",
            "deployment_strategy": "Dispatch water rescue team. Reroute traffic via Margalla Road.",
        },
    },
    {
        "id": "11111111-0000-0000-0000-000000000002",
        "event_type": "FIRE",
        "severity": 4,
        "confidence_score": 0.85,
        "title": "Industrial Fire — Lahore SITE Area",
        "description": "Major fire at textile factory. Dense smoke plume visible. Surrounding area evacuated.",
        "location": "SRID=4326;POINT(74.2892 31.4504)",  # Lahore SITE
        "is_active": True,
        "source": "OFFICIAL",
        "tactical_plan": {
            "assigned_resource_ids": ["aaaa0001-0000-0000-0000-000000000002"],
            "priority_level": "HIGH",
            "deployment_strategy": "3 fire trucks dispatched. Alternate route via Canal Road activated.",
        },
    },
    {
        "id": "11111111-0000-0000-0000-000000000003",
        "event_type": "CIVIL",
        "severity": 3,
        "confidence_score": 0.72,
        "title": "Road Blockage — Karachi Clifton",
        "description": "Major protest blocking Clifton Bridge. Traffic diverted. ETA for clearance: 2 hours.",
        "location": "SRID=4326;POINT(67.0311 24.8138)",  # Karachi Clifton
        "is_active": True,
        "source": "TRAFFIC_API",
        "tactical_plan": {
            "assigned_resource_ids": [],
            "priority_level": "MODERATE",
            "deployment_strategy": "Traffic police deployed. Alternative route via Shahrah-e-Faisal recommended.",
        },
    },
    {
        "id": "11111111-0000-0000-0000-000000000004",
        "event_type": "FLOOD",
        "severity": 4,
        "confidence_score": 0.78,
        "title": "Urban Flooding — Lahore Liberty Market",
        "description": "Drainage system failure. Main boulevard waterlogged. Several shops affected.",
        "location": "SRID=4326;POINT(74.3436 31.5204)",  # Lahore Liberty
        "is_active": True,
        "source": "WEATHER_API",
        "tactical_plan": {
            "assigned_resource_ids": ["aaaa0001-0000-0000-0000-000000000003"],
            "priority_level": "HIGH",
            "deployment_strategy": "Pump trucks deployed. Road closure in effect.",
        },
    },
    {
        "id": "11111111-0000-0000-0000-000000000005",
        "event_type": "UNKNOWN",
        "severity": 2,
        "confidence_score": 0.35,
        "title": "Infrastructure Anomaly — Rawalpindi Saddar",
        "description": "Power outage reported. Multiple signals offline. Verifying cause.",
        "location": "SRID=4326;POINT(73.0479 33.5973)",  # Rawalpindi Saddar
        "is_active": False,
        "source": "IOT",
        "tactical_plan": None,
    },
    {
        "id": "11111111-0000-0000-0000-000000000006",
        "event_type": "CIVIL",
        "severity": 3,
        "confidence_score": 0.67,
        "title": "Traffic Accident — Karachi M9 Motorway",
        "description": "Multi-vehicle pileup. 2 lanes blocked. Emergency services responding.",
        "location": "SRID=4326;POINT(67.1500 24.9300)",  # Karachi M9
        "is_active": True,
        "source": "TRAFFIC_API",
        "tactical_plan": {
            "assigned_resource_ids": ["aaaa0001-0000-0000-0000-000000000004"],
            "priority_level": "MODERATE",
            "deployment_strategy": "2 ambulances and tow trucks dispatched. Lane diversion active.",
        },
    },
]


# ---------------------------------------------------------------------------
# Mock Resource Units
# ---------------------------------------------------------------------------

MOCK_RESOURCES = [
    {
        "id": "aaaa0001-0000-0000-0000-000000000001",
        "unit_type": "WATER_RESCUE",
        "call_sign": "WR-ALPHA-1",
        "current_loc": "SRID=4326;POINT(72.9800 33.6900)",
        "availability_status": "en_route",
    },
    {
        "id": "aaaa0001-0000-0000-0000-000000000002",
        "unit_type": "FIRE_TRUCK",
        "call_sign": "FT-LAHORE-3",
        "current_loc": "SRID=4326;POINT(74.2750 31.4450)",
        "availability_status": "deployed",
    },
    {
        "id": "aaaa0001-0000-0000-0000-000000000003",
        "unit_type": "PUMP_TRUCK",
        "call_sign": "PT-LAHORE-7",
        "current_loc": "SRID=4326;POINT(74.3300 31.5100)",
        "availability_status": "en_route",
    },
    {
        "id": "aaaa0001-0000-0000-0000-000000000004",
        "unit_type": "AMBULANCE",
        "call_sign": "AMB-KHI-2",
        "current_loc": "SRID=4326;POINT(67.1400 24.9200)",
        "availability_status": "deployed",
    },
    {
        "id": "aaaa0001-0000-0000-0000-000000000005",
        "unit_type": "HELICOPTER",
        "call_sign": "HELO-NDRMA-1",
        "current_loc": "SRID=4326;POINT(73.0600 33.6200)",
        "availability_status": "available",
    },
    {
        "id": "aaaa0001-0000-0000-0000-000000000006",
        "unit_type": "AMBULANCE",
        "call_sign": "AMB-ISB-4",
        "current_loc": "SRID=4326;POINT(72.9950 33.6900)",
        "availability_status": "available",
    },
]


# ---------------------------------------------------------------------------
# Mock Audit Trace + AgentSteps
# ---------------------------------------------------------------------------

MOCK_TRACE_ID = "cccc0001-0000-0000-0000-000000000001"

MOCK_AGENT_STEPS = [
    {
        "step_index": 0,
        "agent_name": "ingestor",
        "input_payload": {"raw_signal": "Flash flood at G-10. Pani bhar gaya hai. Cars stranded."},
        "output_payload": {"event_type": "FLOOD", "severity_score": 0.91, "title": "Flash Flood — G-10 Islamabad"},
        "llm_prompt": "Analyze emergency signal: Flash flood at G-10...",
        "llm_response": '{"event_type": "FLOOD", "severity_score": 0.91, "title": "Flash Flood — G-10 Islamabad"}',
        "thought_process": {"reasoning_steps": [{"step": "Extracted event type: FLOOD from Urdu/English mixed signal."}]},
        "confidence_before": 0.0,
        "confidence_after": 0.91,
        "confidence_delta": 0.91,
        "latency_ms": 1240,
    },
    {
        "step_index": 1,
        "agent_name": "skeptic",
        "input_payload": {"incident_id": "11111111-0000-0000-0000-000000000001"},
        "output_payload": {"is_verified": True, "new_status": "active"},
        "llm_prompt": "Evaluate credibility. FLOOD incident. Open-Meteo: precipitation=68mm. Multiple sources corroborate.",
        "llm_response": '{"is_verified": true, "confidence_adjustment": 0.0, "new_status": "active", "rationale": "Cross-referencing with Open-Meteo real-time data confirms 68mm precipitation. Social signals corroborate."}',
        "thought_process": {"reasoning_steps": [{"step": "Cross-referencing with Open-Meteo real-time data. Confirmed 68mm precipitation."}, {"step": "3 independent social media sources corroborate."}]},
        "confidence_before": 0.91,
        "confidence_after": 0.91,
        "confidence_delta": 0.0,
        "latency_ms": 980,
    },
    {
        "step_index": 2,
        "agent_name": "oracle",
        "input_payload": {"incident_id": "11111111-0000-0000-0000-000000000001"},
        "output_payload": {"scenarios_generated": 3, "top_probability": 0.88},
        "llm_prompt": "Generate impact forecast for FLOOD in G-10 Islamabad...",
        "llm_response": '{"scenarios": [{"probability": 0.88, "tti_minutes": 14, "narrative": "Flood will expand to adjacent sectors within 20 minutes given current drainage rates."}]}',
        "thought_process": {"reasoning_steps": [{"step": "Analyzed drainage capacity for G-10."},{"step": "Projected flood spread at 12m²/min."}]},
        "confidence_before": 0.91,
        "confidence_after": 0.91,
        "confidence_delta": 0.0,
        "latency_ms": 2100,
    },
    {
        "step_index": 3,
        "agent_name": "tactician",
        "input_payload": {"incident_id": "11111111-0000-0000-0000-000000000001"},
        "output_payload": {"resources_assigned": ["WR-ALPHA-1"], "strategy": "Water rescue + rerouting"},
        "llm_prompt": "Generate tactical response plan for CRITICAL FLOOD at G-10 Islamabad...",
        "llm_response": '{"assigned_resource_ids": ["aaaa0001-0000-0000-0000-000000000001"], "priority_level": "CRITICAL", "deployment_strategy": "Dispatch water rescue team. Reroute traffic via Margalla Road."}',
        "thought_process": {"reasoning_steps": [{"step": "Identified WR-ALPHA-1 as nearest available water rescue unit (1.2km)."},{"step": "Calculated Margalla Road as optimal alternate route."}]},
        "confidence_before": 0.91,
        "confidence_after": 0.91,
        "confidence_delta": 0.0,
        "latency_ms": 1850,
    },
    {
        "step_index": 4,
        "agent_name": "simulator",
        "input_payload": {"tactical_plan": {"assigned_resource_ids": ["aaaa0001-0000-0000-0000-000000000001"]}},
        "output_payload": {"units_dispatched": ["WR-ALPHA-1"], "status": "en_route"},
        "thought_process": {"reasoning_steps": [{"step": "Updated ResourceUnit WR-ALPHA-1 → en_route in database."}]},
        "confidence_before": 0.91,
        "confidence_after": 0.91,
        "confidence_delta": 0.0,
        "latency_ms": 120,
    },
]


# ---------------------------------------------------------------------------
# Seed function
# ---------------------------------------------------------------------------

async def seed():
    from backend.db.session import engine
    from backend.db.base import Base
    import backend.models.incident
    import backend.models.trace

    # Drop all existing tables using CASCADE to bypass the circular dependency 
    # between audit_traces and signals_staging
    print("🗑️ Dropping existing tables (CASCADE)...")
    async with engine.begin() as conn:
        from sqlalchemy import text
        await conn.execute(text("DROP TABLE IF EXISTS agent_steps CASCADE;"))
        await conn.execute(text("DROP TABLE IF EXISTS audit_traces CASCADE;"))
        await conn.execute(text("DROP TABLE IF EXISTS signals_staging CASCADE;"))
        await conn.execute(text("DROP TABLE IF EXISTS incidents CASCADE;"))
        await conn.execute(text("DROP TABLE IF EXISTS resource_units CASCADE;"))

    print("🏗️ Creating clean schema...")
    await init_db()

    async with AsyncSessionLocal() as session:
        print("🌱 Seeding ResourceUnits...")
        for r in MOCK_RESOURCES:
            resource = ResourceUnit(
                id=uuid.UUID(r["id"]),
                unit_type=r["unit_type"],
                call_sign=r["call_sign"],
                current_loc=r["current_loc"],
                availability_status=r["availability_status"],
            )
            session.add(resource)

        print("🌱 Seeding Incidents...")
        for inc in MOCK_INCIDENTS:
            incident = Incident(
                id=uuid.UUID(inc["id"]),
                event_type=inc["event_type"],
                severity=inc["severity"],
                confidence_score=inc["confidence_score"],
                title=inc["title"],
                description=inc["description"],
                location=inc["location"],
                is_active=inc["is_active"],
                source=inc["source"],
                tactical_plan=inc["tactical_plan"],
            )
            session.add(incident)

        print("🌱 Seeding AuditTrace...")
        trace = AuditTrace(
            id=uuid.UUID(MOCK_TRACE_ID),
            signal_id=None,
            status="completed",
            redacted=False,
        )
        session.add(trace)
        await session.flush()

        print("🌱 Seeding AgentSteps...")
        for i, step_data in enumerate(MOCK_AGENT_STEPS):
            step = AgentStep(
                trace_id=uuid.UUID(MOCK_TRACE_ID),
                step_index=step_data["step_index"],
                agent_name=step_data["agent_name"],
                input_payload=step_data["input_payload"],
                output_payload=step_data["output_payload"],
                llm_prompt=step_data.get("llm_prompt"),
                llm_response=step_data.get("llm_response"),
                thought_process=step_data.get("thought_process"),
                confidence_before=step_data.get("confidence_before", 0.0),
                confidence_after=step_data.get("confidence_after", 0.0),
                confidence_delta=step_data.get("confidence_delta", 0.0),
                latency_ms=step_data.get("latency_ms", 0),
            )
            session.add(step)

        await session.commit()
        print("✅ Mock data seeded successfully!")
        print(f"   → {len(MOCK_INCIDENTS)} incidents")
        print(f"   → {len(MOCK_RESOURCES)} resource units")
        print(f"   → 1 audit trace with {len(MOCK_AGENT_STEPS)} agent steps")


if __name__ == "__main__":
    asyncio.run(seed())
