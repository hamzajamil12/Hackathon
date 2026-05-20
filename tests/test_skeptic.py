"""
Tests — Skeptic Agent & Orchestration Graph
===========================================
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

# ===========================================================================
# 1. API Tests (backend/api/signals.py)
# ===========================================================================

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


@pytest.fixture
def app_with_mocks(mock_session):
    """FastAPI app with overridden dependencies."""
    from backend.main import app
    from backend.db.session import get_session

    async def override_get_session():
        yield mock_session

    app.dependency_overrides[get_session] = override_get_session
    yield app
    app.dependency_overrides.clear()


@pytest.mark.asyncio
@pytest.mark.http
class TestGraphEndpointHTTP:
    """Test the POST /api/v1/signals/ingest route calls the graph."""

    @patch("backend.api.signals.BackgroundTasks.add_task")
    async def test_ingest_signal_triggers_pipeline(self, mock_add_task, app_with_mocks, mock_session):
        async with AsyncClient(
            transport=ASGITransport(app=app_with_mocks), base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/v1/signals/ingest",
                json={
                    "source_type": "SOCIAL",
                    "raw_data": {"tweet": "Fire at the station!"},
                },
            )

        assert resp.status_code == 202
        data = resp.json()
        assert "trace_id" in data
        assert "signal_id" in data
        
        # Verify the pipeline was scheduled
        mock_add_task.assert_called_once()
        args = mock_add_task.call_args[0]
        from backend.agents.graph import run_crisis_pipeline
        assert args[0] == run_crisis_pipeline
        assert str(args[1]) == data["signal_id"]


# ===========================================================================
# 2. Agent Tests (backend/agents/skeptic.py)
# ===========================================================================

@pytest.mark.asyncio
@pytest.mark.unit
class TestSkepticAgent:
    """Unit tests for the Skeptic ADK Agent."""

    @patch("backend.agents.skeptic.LlmAgent.generate_structured")
    async def test_agent_verifies_incident_and_adjusts_confidence(self, mock_generate, mock_session):
        from backend.agents.skeptic import SkepticAgent, VerificationResult
        from backend.models.incident import Incident, SignalStaging
        
        incident_id = uuid.uuid4()
        trace_id = uuid.uuid4()
        
        # Mock DB Incident
        incident_mock = MagicMock(spec=Incident)
        incident_mock.id = incident_id
        incident_mock.event_type = "FIRE"
        incident_mock.title = "Test Fire"
        incident_mock.confidence_score = 0.5
        incident_mock.is_active = True
        mock_session.get.return_value = incident_mock
        
        # Mock DB Signals
        signal_mock = MagicMock(spec=SignalStaging)
        signal_mock.source_type = "SOCIAL"
        signal_mock.raw_data = {"text": "fire"}
        
        signals_result = MagicMock()
        signals_result.scalars().all.return_value = [signal_mock, signal_mock]
        mock_session.execute.return_value = signals_result
        
        # Mock LLM response
        extracted = VerificationResult(
            is_verified=True,
            confidence_adjustment=0.4, # +0.4 -> 0.9 total
            new_status="active",
            rationale="Multiple sources confirm the fire."
        )
        mock_generate.return_value = (extracted, {"reasoning_steps": []})
        
        # Run agent
        agent = SkepticAgent()
        await agent.run(incident_id, trace_id, mock_session)
        
        # Verify LLM was called
        mock_generate.assert_called_once()
        
        # Verify confidence was adjusted mathematically
        assert incident_mock.confidence_score == 0.9
        assert incident_mock.is_active is True
        
        # Verify DB operations: AgentStep added
        add_calls = mock_session.add.call_args_list
        assert any(call[0][0].__class__.__name__ == "AgentStep" for call in add_calls)

    @patch("backend.agents.skeptic.LlmAgent.generate_structured")
    async def test_agent_flags_false_positive(self, mock_generate, mock_session):
        from backend.agents.skeptic import SkepticAgent, VerificationResult
        from backend.models.incident import Incident
        
        incident_id = uuid.uuid4()
        trace_id = uuid.uuid4()
        
        # Mock DB Incident
        incident_mock = MagicMock(spec=Incident)
        incident_mock.id = incident_id
        incident_mock.event_type = "UNKNOWN"
        incident_mock.title = "Loud bang"
        incident_mock.confidence_score = 0.3
        incident_mock.is_active = True
        mock_session.get.return_value = incident_mock
        
        signals_result = MagicMock()
        signals_result.scalars().all.return_value = []
        mock_session.execute.return_value = signals_result
        
        # Mock LLM response
        extracted = VerificationResult(
            is_verified=False,
            confidence_adjustment=-0.3, # Drops to 0.0
            new_status="false_positive",
            rationale="No corroborating evidence."
        )
        mock_generate.return_value = (extracted, {"reasoning_steps": []})
        
        # Run agent
        agent = SkepticAgent()
        await agent.run(incident_id, trace_id, mock_session)
        
        # Verify active status was mutated
        assert incident_mock.confidence_score == 0.0
        assert incident_mock.is_active is False
