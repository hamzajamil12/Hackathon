# tests/conftest.py
"""
Shared pytest fixtures for the CIRO test suite.

Environment patching
--------------------
Unit and HTTP-layer tests must not require a .env file with real credentials.
We patch Settings at the module level so imports of backend.schemas.pydantic_models
and backend.db.session succeed without GCP_PROJECT / DB_URL / API_SECRET_KEY set.
"""
import os
import sys
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Patch required env vars before any backend module is imported.
# These are collected at session start via pytest's conftest loading order.
# ---------------------------------------------------------------------------
os.environ.setdefault("GCP_PROJECT", "test-project")
os.environ.setdefault("GCP_LOCATION", "us-central1")
os.environ.setdefault("DB_URL", "postgresql+asyncpg://ciro:ciro@localhost:5432/ciro_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("API_SECRET_KEY", "test-secret-key-that-is-long-enough-32chars")
os.environ.setdefault("DEBUG", "true")

# ---------------------------------------------------------------------------
# Mock vertexai so tests don't hang trying to reach GCP metadata server
# ---------------------------------------------------------------------------
mock_vertexai = MagicMock()
sys.modules["vertexai"] = mock_vertexai
sys.modules["vertexai.generative_models"] = MagicMock()
