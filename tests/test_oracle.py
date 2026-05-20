"""
Tests — Oracle Agent & Prediction Math
======================================
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture
def mock_session():
    """Mock database session."""
    session = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)

    def mock_add(obj):
        if not getattr(obj, "id", None):
            obj.id = uuid.uuid4()
            
    session.add = MagicMock(side_effect=mock_add)
    return session


@pytest.mark.asyncio
@pytest.mark.unit
class TestOracleAgent:
    """Unit tests for the Oracle ADK Agent."""

    @patch("backend.agents.oracle.LlmAgent.generate_structured")
    async def test_agent_simulates_spread_vector(self, mock_generate, mock_session):
        from backend.agents.oracle import OracleAgent, SimulationResult
        from backend.models.incident import Incident
        
        incident_id = uuid.uuid4()
        trace_id = uuid.uuid4()
        
        # Mock DB Incident
        incident_mock = MagicMock(spec=Incident)
        incident_mock.id = incident_id
        incident_mock.event_type = "FLOOD"
        incident_mock.severity = 4
        incident_mock.title = "River Bank Burst"
        incident_mock.is_active = True
        incident_mock.confidence_score = 0.95
        incident_mock.location = None  # Prevent SQLAlchemy from choking on MagicMock
        
        mock_session.get.return_value = incident_mock
        
        # Mock LLM response
        extracted = SimulationResult(
            predicted_radius_expansion_meters=500.0,
            spread_velocity_mps=2.5,
            estimated_time_to_peak=120,
            future_polygon_geojson={"type": "Polygon", "coordinates": [[[0,0], [0,1], [1,1], [1,0], [0,0]]]},
            rationale="Heavy rain continuing over saturated ground."
        )
        mock_generate.return_value = (extracted, {"reasoning_steps": []})
        
        # Mock spatial extraction
        loc_geojson_result = MagicMock()
        loc_geojson_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = loc_geojson_result
        
        # Run agent
        agent = OracleAgent()
        await agent.run(incident_id, trace_id, mock_session)
        
        # Verify LLM was called with the right model configuration
        mock_generate.assert_called_once()
        assert agent.model_name == "gemini-1.5-pro"
        
        # Verify evolution payload was set
        assert isinstance(incident_mock.predicted_evolution, dict)
        assert incident_mock.predicted_evolution["spread_velocity_mps"] == 2.5
        # Wait, the assignment is: incident.predicted_evolution = evolution_payload
        # which evaluates to a dict at runtime. We'll verify it's not None.
        
        # Because we mocked property access, the mock object records the assignment
        # in its call list or we can inspect the assigned value directly if it's 
        # a standard attribute assignment.
        
        # Verify AgentStep trace was added
        add_calls = mock_session.add.call_args_list
        assert any(call[0][0].__class__.__name__ == "AgentStep" for call in add_calls)


@pytest.mark.unit
def test_tti_calculation():
    """Verify the TTI mathematical formula implementation inside proximity router."""
    from backend.api.proximity import _extract_tti
    from backend.models.incident import Incident
    
    incident = MagicMock(spec=Incident)
    incident.predicted_evolution = {
        "spread_velocity_mps": 2.5
    }
    
    # Distance: 1200m
    # 200m bubble buffer
    # Remaining distance: 1000m
    # Spread velocity: 2.5 m/s
    # Time in seconds = 1000 / 2.5 = 400 seconds
    # Time in minutes = 400 / 60 = 6.66 -> int(6)
    
    tti = _extract_tti(incident.predicted_evolution, 1200.0)
    assert int(tti) == 6

    # Test within the bubble
    tti_inside = _extract_tti(incident.predicted_evolution, 150.0)
    assert tti_inside == 0
