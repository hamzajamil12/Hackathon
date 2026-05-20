"""
Tests — Tactician Agent
=======================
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
class TestTacticianAgent:
    """Unit tests for the Tactician ADK Agent."""

    @patch("backend.agents.tactician.LlmAgent.generate_structured")
    async def test_agent_allocates_resources(self, mock_generate, mock_session):
        from backend.agents.tactician import TacticianAgent, AllocationPlan
        from backend.models.incident import Incident, ResourceUnit
        
        incident_id = uuid.uuid4()
        trace_id = uuid.uuid4()
        resource_id = str(uuid.uuid4())
        
        # Mock DB Incident
        incident_mock = MagicMock(spec=Incident)
        incident_mock.id = incident_id
        incident_mock.event_type = "FIRE"
        incident_mock.severity = 5
        incident_mock.title = "Warehouse Fire"
        incident_mock.is_active = True
        incident_mock.predicted_evolution = {"spread_velocity_mps": 2.5}
        
        mock_session.get.return_value = incident_mock
        
        # Mock DB Resources
        resource_mock = MagicMock(spec=ResourceUnit)
        resource_mock.id = resource_id
        resource_mock.unit_type = "FIRE_TRUCK"
        resource_mock.call_sign = "E-42"
        resource_mock.availability_status = "available"
        resource_mock.capacity = {"personnel": 4}
        
        resources_result = MagicMock()
        resources_result.scalars().all.return_value = [resource_mock]
        mock_session.execute.return_value = resources_result
        
        # Mock LLM response
        extracted = AllocationPlan(
            assigned_resource_ids=[resource_id],
            priority_level="High",
            deployment_strategy="Containment",
            justification="Prioritizing E-42 due to its 5km proximity to the 2.5mps expanding fire."
        )
        mock_generate.return_value = (extracted, {"reasoning_steps": []})
        
        # Run agent
        agent = TacticianAgent()
        await agent.run(incident_id, trace_id, mock_session)
        
        # Verify LLM was called with Gemini Flash
        mock_generate.assert_called_once()
        assert agent.model_name == "gemini-1.5-flash"
        
        # Verify tactical payload was set
        assert isinstance(incident_mock.tactical_plan, dict)
        assert incident_mock.tactical_plan["priority_level"] == "High"
        assert incident_mock.tactical_plan["justification"] == extracted.justification
        
        # Verify AgentStep trace was added
        add_calls = mock_session.add.call_args_list
        assert any(call[0][0].__class__.__name__ == "AgentStep" for call in add_calls)
