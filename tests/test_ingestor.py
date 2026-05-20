"""
Tests — Signals API & Ingestor Agent
====================================
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ===========================================================================
# 1. API Tests (backend/api/signals.py)
# ===========================================================================

@pytest.fixture
def mock_session():
    """Mock database session."""
    session = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    
    # Mock flush to assign an ID to objects
    async def mock_flush(*args, **kwargs):
        # Fallback for AsyncMock where session.new isn't automatically populated
        pass

    # Mock add to assign IDs immediately since session.new doesn't track on mock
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





# ===========================================================================
# 2. Agent Tests (backend/agents/ingestor.py)
# ===========================================================================

@pytest.mark.asyncio
@pytest.mark.unit
class TestIngestorAgent:
    """Unit tests for the Ingestor ADK Agent."""

    @patch("backend.agents.ingestor.LlmAgent.generate_structured")
    async def test_agent_creates_new_incident(self, mock_generate, mock_session):
        from backend.agents.ingestor import IngestorAgent, ExtractedSignal
        from backend.models.incident import SignalStaging
        
        # Mock DB Signal
        signal_id = uuid.uuid4()
        trace_id = uuid.uuid4()
        signal_mock = MagicMock(spec=SignalStaging)
        signal_mock.id = signal_id
        signal_mock.raw_data = {"test": "data"}
        signal_mock.location = None # Force LLM extracted coords to be used
        mock_session.get.return_value = signal_mock
        
        # Mock no existing deduplicated incidents
        dedupe_result = MagicMock()
        dedupe_result.scalar_one_or_none.return_value = None
        
        # Mock geo extraction via ST_AsGeoJSON
        loc_geojson_result = MagicMock()
        loc_geojson_result.scalar_one_or_none.return_value = None
        
        mock_session.execute.side_effect = [loc_geojson_result, dedupe_result]
        
        # Mock LLM response
        extracted = ExtractedSignal(
            event_type="FLOOD",
            severity_score=0.8,
            lat=51.5,
            lon=-0.1,
            title="Thames Flood"
        )
        mock_generate.return_value = (extracted, {"reasoning_steps": []})
        
        # Run agent
        agent = IngestorAgent()
        await agent.run(signal_id, trace_id, mock_session)
        
        # Verify LLM was called
        mock_generate.assert_called_once()
        
        # Verify DB operations: new Incident added, new AgentStep added
        add_calls = mock_session.add.call_args_list
        added_classes = [call[0][0].__class__.__name__ for call in add_calls]
        assert "Incident" in added_classes
        assert "AgentStep" in added_classes
        
        # Verify signal was updated
        assert signal_mock.processed is True
