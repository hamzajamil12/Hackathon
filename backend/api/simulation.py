"""
Simulation API Router
======================
Endpoints that simulate the execution of crisis response actions.
These are critical for demonstrating Requirement 5 (Action Simulation).

Endpoints:
  POST /api/v1/simulate/run         — full simulation: dispatch + alert + reroute
  POST /api/v1/simulate/alert       — generate a simulated push alert
  GET  /api/v1/simulate/ticket/{id} — get the emergency ticket for an incident
  GET  /api/v1/incidents/{id}/situation-report — human-readable AI analysis
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.session import get_session
from backend.models.incident import Incident, ResourceUnit
from backend.models.trace import AgentStep, AuditTrace

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/simulate", tags=["Simulation"])
incidents_router = APIRouter(prefix="/api/v1/incidents", tags=["Incidents"])


# ── Pydantic Schemas ───────────────────────────────────────────────────────

class SimulatedAlert(BaseModel):
    alert_id: str
    incident_id: str
    title: str
    message: str
    severity: str
    affected_zones: list[str]
    issued_at: str
    channels: list[str]


class EmergencyTicket(BaseModel):
    ticket_id: str
    incident_id: str
    incident_title: str
    event_type: str
    severity_level: int
    status: str
    assigned_units: list[dict[str, Any]]
    deployment_strategy: str
    created_at: str
    estimated_resolution_mins: int


class RerouteData(BaseModel):
    incident_id: str
    blocked_route: str
    alternate_routes: list[dict[str, Any]]
    waypoints: list[dict[str, float]]


class SimulationRunResult(BaseModel):
    simulation_id: str
    incident_id: str
    timestamp: str
    # Before state
    before: dict[str, Any]
    # After state
    after: dict[str, Any]
    # Generated outputs
    alert: SimulatedAlert
    ticket: EmergencyTicket
    reroute: RerouteData
    outcome_summary: str


class SituationReport(BaseModel):
    incident_id: str
    title: str
    event_type: str
    severity: int
    confidence_pct: int
    status: str
    situation_summary: str
    contributing_signals: list[str]
    oracle_forecast: dict[str, Any] | None
    tactical_plan: dict[str, Any] | None
    generated_at: str


# ── Helpers ───────────────────────────────────────────────────────────────

SEVERITY_LABELS = {1: "MINIMAL", 2: "LOW", 3: "MODERATE", 4: "HIGH", 5: "CRITICAL"}

REROUTE_TEMPLATES: dict[str, dict] = {
    "FLOOD": {
        "blocked_route": "Main Boulevard — Waterlogged",
        "alternate_routes": [
            {"name": "Margalla Road (North)", "estimated_delay_mins": 8, "status": "CLEAR"},
            {"name": "Expressway Bypass (East)", "estimated_delay_mins": 12, "status": "CLEAR"},
        ],
        "waypoints": [
            {"latitude": 33.6920, "longitude": 72.9850},
            {"latitude": 33.7010, "longitude": 72.9780},
            {"latitude": 33.7080, "longitude": 72.9900},
        ],
    },
    "FIRE": {
        "blocked_route": "Factory District Road — Smoke Hazard",
        "alternate_routes": [
            {"name": "Canal Road (South)", "estimated_delay_mins": 6, "status": "CLEAR"},
            {"name": "Ring Road (West)", "estimated_delay_mins": 10, "status": "CLEAR"},
        ],
        "waypoints": [
            {"latitude": 31.4550, "longitude": 74.2820},
            {"latitude": 31.4620, "longitude": 74.2750},
            {"latitude": 31.4700, "longitude": 74.2830},
        ],
    },
    "CIVIL": {
        "blocked_route": "Main Road — Protest/Blockage",
        "alternate_routes": [
            {"name": "Shahrah-e-Faisal", "estimated_delay_mins": 15, "status": "CONGESTED"},
            {"name": "Clifton Bridge West", "estimated_delay_mins": 7, "status": "CLEAR"},
        ],
        "waypoints": [
            {"latitude": 24.8200, "longitude": 67.0280},
            {"latitude": 24.8150, "longitude": 67.0200},
            {"latitude": 24.8100, "longitude": 67.0150},
        ],
    },
}

ALERT_TEMPLATES: dict[str, str] = {
    "FLOOD":     "FLASH FLOOD ALERT: Water levels rising rapidly. Do NOT enter flooded areas. Move to higher ground immediately. Emergency services are en route.",
    "FIRE":      "FIRE EMERGENCY: Large-scale fire detected. Evacuate the area immediately. Avoid smoke inhalation. Fire units dispatched.",
    "CIVIL":     "TRAFFIC ALERT: Major road blockage detected. Avoid the area and use alternate routes. Traffic police deployed.",
    "EARTHQUAKE":"EARTHQUAKE DETECTED: Take cover immediately. Stay away from windows and structures. Assess for injuries.",
    "HURRICANE": "STORM WARNING: High winds and heavy rainfall imminent. Stay indoors. Avoid travel.",
    "CHEMICAL":  "HAZMAT ALERT: Chemical hazard detected. Evacuate the area upwind. Do NOT attempt to assist without protective equipment.",
    "PANDEMIC":  "HEALTH ALERT: Outbreak detected in your area. Follow containment protocols. Contact health services.",
    "UNKNOWN":   "EMERGENCY ALERT: Anomaly detected in your area. Exercise caution and await further instructions.",
}


def _generate_alert(incident: Incident) -> SimulatedAlert:
    severity_label = SEVERITY_LABELS.get(incident.severity, "UNKNOWN")
    msg = ALERT_TEMPLATES.get(incident.event_type, ALERT_TEMPLATES["UNKNOWN"])
    return SimulatedAlert(
        alert_id=f"ALT-{str(uuid.uuid4())[:8].upper()}",
        incident_id=str(incident.id),
        title=f"[{severity_label}] {incident.title}",
        message=msg,
        severity=severity_label,
        affected_zones=[f"Zone-{incident.event_type[:3]}-{str(incident.id)[:4].upper()}"],
        issued_at=datetime.now(timezone.utc).isoformat(),
        channels=["PUSH_NOTIFICATION", "SMS_BROADCAST", "SIREN_NETWORK", "CIRO_MOBILE"],
    )


def _generate_ticket(incident: Incident, resources: list[ResourceUnit]) -> EmergencyTicket:
    plan = incident.tactical_plan or {}
    assigned = [
        {"unit_id": str(r.id), "call_sign": r.call_sign, "type": r.unit_type, "status": r.availability_status}
        for r in resources
    ]
    tti = 15
    if incident.predicted_evolution:
        tti = incident.predicted_evolution.get("estimated_time_to_peak", 15)

    return EmergencyTicket(
        ticket_id=f"TKT-{str(uuid.uuid4())[:8].upper()}",
        incident_id=str(incident.id),
        incident_title=incident.title,
        event_type=incident.event_type,
        severity_level=incident.severity,
        status="ACTIVE_RESPONSE",
        assigned_units=assigned,
        deployment_strategy=plan.get("deployment_strategy", "Standard emergency protocol activated."),
        created_at=datetime.now(timezone.utc).isoformat(),
        estimated_resolution_mins=tti * 3,
    )


def _generate_reroute(incident: Incident) -> RerouteData:
    template = REROUTE_TEMPLATES.get(incident.event_type, REROUTE_TEMPLATES.get("CIVIL", {}))
    return RerouteData(
        incident_id=str(incident.id),
        blocked_route=template.get("blocked_route", "Unknown Route"),
        alternate_routes=template.get("alternate_routes", []),
        waypoints=template.get("waypoints", []),
    )


# ── Endpoints ─────────────────────────────────────────────────────────────

@router.post(
    "/run/{incident_id}",
    response_model=SimulationRunResult,
    summary="Run full action simulation for an incident",
    description="Simulates the complete crisis response: generates alert, emergency ticket, and traffic reroute data. Returns before/after state for outcome visualization.",
)
async def run_simulation(
    incident_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> SimulationRunResult:
    """Full simulation run — covers Requirement 5 (Action Simulation)."""
    incident = await session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found.")

    # Fetch assigned resources
    plan = incident.tactical_plan or {}
    assigned_ids_raw = plan.get("assigned_resource_ids", [])
    resources = []
    if assigned_ids_raw:
        uid_list = [uuid.UUID(uid) if isinstance(uid, str) else uid for uid in assigned_ids_raw]
        res = await session.execute(select(ResourceUnit).where(ResourceUnit.id.in_(uid_list)))
        resources = list(res.scalars().all())

    # Before state (what the situation was)
    before_state = {
        "incident_active": incident.is_active,
        "confidence_score": incident.confidence_score,
        "resources_deployed": 0,
        "traffic_status": "BLOCKED" if incident.event_type in ("FLOOD", "FIRE", "CIVIL") else "NORMAL",
        "alerts_issued": 0,
    }

    # Simulate: update resource statuses
    for r in resources:
        r.availability_status = "en_route"

    await session.commit()

    # After state (post-response)
    after_state = {
        "incident_active": incident.is_active,
        "confidence_score": incident.confidence_score,
        "resources_deployed": len(resources),
        "traffic_status": "REROUTED",
        "alerts_issued": 1,
        "estimated_reduction_pct": min(85, incident.severity * 15),
    }

    # Generate outputs
    alert = _generate_alert(incident)
    ticket = _generate_ticket(incident, resources)
    reroute = _generate_reroute(incident)

    severity_label = SEVERITY_LABELS.get(incident.severity, "UNKNOWN")
    outcome = (
        f"Simulation complete for [{severity_label}] {incident.event_type} incident. "
        f"{len(resources)} unit(s) dispatched. Traffic rerouted via {reroute.alternate_routes[0]['name'] if reroute.alternate_routes else 'alternate route'}. "
        f"Alert broadcast on {len(alert.channels)} channels. "
        f"Estimated impact reduction: {after_state['estimated_reduction_pct']}%."
    )

    return SimulationRunResult(
        simulation_id=f"SIM-{str(uuid.uuid4())[:8].upper()}",
        incident_id=str(incident_id),
        timestamp=datetime.now(timezone.utc).isoformat(),
        before=before_state,
        after=after_state,
        alert=alert,
        ticket=ticket,
        reroute=reroute,
        outcome_summary=outcome,
    )


@router.post(
    "/alert/{incident_id}",
    response_model=SimulatedAlert,
    summary="Issue a simulated emergency alert",
)
async def issue_alert(
    incident_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> SimulatedAlert:
    incident = await session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return _generate_alert(incident)


@router.get(
    "/ticket/{incident_id}",
    response_model=EmergencyTicket,
    summary="Get the emergency ticket for an incident",
)
async def get_ticket(
    incident_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> EmergencyTicket:
    incident = await session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
    plan = incident.tactical_plan or {}
    assigned_ids = plan.get("assigned_resource_ids", [])
    resources = []
    if assigned_ids:
        uid_list = [uuid.UUID(uid) if isinstance(uid, str) else uid for uid in assigned_ids]
        res = await session.execute(select(ResourceUnit).where(ResourceUnit.id.in_(uid_list)))
        resources = list(res.scalars().all())
    return _generate_ticket(incident, resources)


@router.get(
    "/reroute/{incident_id}",
    response_model=RerouteData,
    summary="Get simulated traffic reroute data for an incident",
)
async def get_reroute(
    incident_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> RerouteData:
    incident = await session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return _generate_reroute(incident)


# ── Situation Report (Req 3) ──────────────────────────────────────────────

@incidents_router.get(
    "/{incident_id}/situation-report",
    response_model=SituationReport,
    summary="Get a human-readable situation analysis for an incident",
    description="Returns the combined reasoning output from the Skeptic + Oracle agents as a structured situation report.",
)
async def get_situation_report(
    incident_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> SituationReport:
    incident = await session.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    # Fetch contributing agent steps
    steps_res = await session.execute(
        select(AgentStep)
        .join(AuditTrace, AgentStep.trace_id == AuditTrace.id)
        .where(AuditTrace.signal_id.isnot(None))
        .order_by(AgentStep.step_index)
        .limit(10)
    )
    steps = list(steps_res.scalars().all())

    contributing = []
    for step in steps:
        if step.agent_name in ("ingestor", "skeptic"):
            msg = step.output_payload.get("action") or step.output_payload.get("new_status") or step.agent_name
            contributing.append(f"[{step.agent_name.upper()}]: {msg}")

    # Build situation summary
    evolution = incident.predicted_evolution or {}
    severity_label = SEVERITY_LABELS.get(incident.severity, "UNKNOWN")
    plan = incident.tactical_plan or {}

    summary_parts = [
        f"A {severity_label} {incident.event_type} incident has been detected: '{incident.title}'.",
        f"AI confidence in this assessment is {int(incident.confidence_score * 100)}%.",
    ]
    if evolution.get("spread_velocity_mps"):
        summary_parts.append(
            f"Oracle predicts a spread velocity of {evolution['spread_velocity_mps']:.1f} m/s "
            f"with an estimated time to peak of {evolution.get('estimated_time_to_peak', 'N/A')} minutes."
        )
    if plan.get("deployment_strategy"):
        summary_parts.append(f"Tactical Response: {plan['deployment_strategy']}")

    return SituationReport(
        incident_id=str(incident.id),
        title=incident.title,
        event_type=incident.event_type,
        severity=incident.severity,
        confidence_pct=int(incident.confidence_score * 100),
        status="ACTIVE" if incident.is_active else "RESOLVED",
        situation_summary=" ".join(summary_parts),
        contributing_signals=contributing or ["[INGESTOR]: Signal extracted from raw input."],
        oracle_forecast=evolution or None,
        tactical_plan=plan or None,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
