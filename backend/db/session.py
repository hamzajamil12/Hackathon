"""
PostgreSQL Async Session Factory
----------------------------------
Configures SQLAlchemy's async engine and session factory for the PostGIS
database.  Connection parameters are read via pydantic-settings (Settings)
which resolves them from the .env file or environment variables at import time.

Module-level singletons
-----------------------
  engine             : AsyncEngine
      Single shared connection pool.  Configured for real-time workloads:
      pool_size=20, max_overflow=40 — supports 60 concurrent DB operations
      before queuing, which is appropriate for a crisis-response platform
      where concurrent agent pipeline runs and API requests overlap.

  AsyncSessionLocal  : async_sessionmaker[AsyncSession]
      Factory bound to the engine.  expire_on_commit=False prevents
      SQLAlchemy from expiring loaded attributes after a commit, which
      avoids DetachedInstanceError in async contexts where lazy loading
      is not supported.

FastAPI dependency
------------------
  get_session()  — yields an AsyncSession with automatic commit / rollback.

Startup utility
---------------
  init_db()  — creates all ORM-registered tables.  For development only;
               production uses Alembic migrations.
"""

from __future__ import annotations

import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.core.config import settings

logger = logging.getLogger(__name__)

# ===========================================================================
# Configuration
# ===========================================================================

# Load settings once at module import.  Any missing required env vars will
# raise a ValidationError here, failing fast before the server accepts traffic.


# ===========================================================================
# Async Engine
# ===========================================================================

engine = create_async_engine(
    # asyncpg DSN: postgresql+asyncpg://user:password@host:port/dbname
    settings.db_url,

    # -------------------------------------------------------------------
    # Connection pool — tuned for real-time, high-concurrency workloads
    # -------------------------------------------------------------------
    # pool_size     : steady-state connections kept alive in the pool.
    #                 20 covers 4 concurrent pipeline runs × 5 DB ops each.
    pool_size=20,

    # max_overflow  : additional connections allowed above pool_size.
    #                 40 provides headroom for request spikes without OOM.
    max_overflow=40,

    # pool_timeout  : seconds to wait for a connection before raising.
    pool_timeout=30,

    # pool_recycle  : recycle connections after N seconds to avoid
    #                 stale connections being killed by the Postgres
    #                 idle_in_transaction_session_timeout.
    pool_recycle=1_800,  # 30 minutes

    # pool_pre_ping : issue a lightweight "SELECT 1" before handing a
    #                 connection to a caller; transparently reconnects
    #                 after a network blip or Postgres restart.
    pool_pre_ping=True,

    # -------------------------------------------------------------------
    # Observability
    # -------------------------------------------------------------------
    # echo only in debug mode to avoid drowning prod logs with SQL.
    echo=settings.debug,

    # echo_pool=True logs connection checkout / checkin events — useful
    # for diagnosing pool exhaustion in staging.
    echo_pool=settings.debug,
)

# ===========================================================================
# Session Factory
# ===========================================================================

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    # expire_on_commit=False keeps attribute values accessible after commit
    # without triggering an implicit SELECT in an async context.
    expire_on_commit=False,
    # autoflush=False gives us explicit control over when pending changes
    # are flushed to the DB — critical in multi-step agent transactions.
    autoflush=False,
)

# ===========================================================================
# FastAPI Dependency — get_session
# ===========================================================================

async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield a database session scoped to a single HTTP request.

    Usage::

        from fastapi import Depends
        from sqlalchemy.ext.asyncio import AsyncSession
        from backend.db.session import get_session

        @router.get("/incidents/{id}")
        async def get_incident(
            incident_id: str,
            session: AsyncSession = Depends(get_session),
        ):
            result = await session.get(Incident, incident_id)
            ...

    Commit / rollback contract
    --------------------------
    - On success: the session is committed before it is closed.
    - On any exception: the session is rolled back, then the exception
      propagates so FastAPI's exception handlers can return the correct
      HTTP response.  The connection is always returned to the pool.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ===========================================================================
# Startup Utility — init_db
# ===========================================================================

async def init_db() -> None:
    """
    Create all tables declared in the ORM metadata registry.

    When to use
    -----------
    - Local development: called from FastAPI's lifespan on startup so
      developers get a ready schema without running Alembic manually.
    - CI / integration tests: called in the test fixture setup.

    Production
    ----------
    Do NOT use this in production.  Run Alembic migrations instead:
        alembic upgrade head

    Model registration
    ------------------
    Models must be imported before `Base.metadata.create_all()` is called
    so SQLAlchemy can discover all mapped tables.  The imports below are
    intentional side-effect imports.
    """
    # Register all models with the metadata registry
    import backend.models.incident  # noqa: F401  — Incident, SignalStaging, ResourceUnit
    import backend.models.trace     # noqa: F401  — AuditTrace, AgentStep

    from backend.db.base import Base

    logger.info("Initialising database schema via ORM metadata …")
    async with engine.begin() as conn:
        # create_all is synchronous; run_sync bridges the async / sync boundary
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema ready.")


async def dispose_engine() -> None:
    """
    Gracefully close all connections in the pool.

    Called from FastAPI's lifespan shutdown hook to ensure all in-flight
    queries complete and connections are returned cleanly before the process
    exits — critical in Cloud Run where SIGTERM is sent with a short deadline.
    """
    await engine.dispose()
    logger.info("Database engine disposed.")
