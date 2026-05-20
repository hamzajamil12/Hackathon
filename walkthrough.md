# CIRO Monorepo Scaffold — Walkthrough

## What Was Built

A production-grade Python/React Native monorepo scaffold for the **Crisis Intelligence & Response Orchestrator (CIRO)** at `d:\Projects\Hackathon`.

---

## Final Structure

```
Hackathon/
├── .env.example                          ← All env vars with inline docs
├── docker-compose.yml                    ← PostGIS 16-3.4, Redis 7, optional pgAdmin
│
├── backend/
│   ├── main.py                           ← FastAPI app factory + lifespan + CORS
│   ├── requirements.txt                  ← All specified + supporting deps
│   │
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── ingestor.py                   ← Signal Fusion Agent stub
│   │   ├── skeptic.py                    ← Truth Verification Agent stub
│   │   ├── oracle.py                     ← Predictive Simulation Agent stub
│   │   ├── tactician.py                  ← Resource Allocation Agent stub
│   │   └── graph.py                      ← Vertex ADK DAG orchestration stub
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── proximity.py                  ← 200 m geo-bubble endpoints (3 routes)
│   │   ├── signals.py                    ← Signal ingestion endpoints (4 routes)
│   │   └── traces.py                     ← Antigravity trace endpoints (4 routes)
│   │
│   ├── db/
│   │   ├── base.py                       ← SQLAlchemy DeclarativeBase
│   │   ├── session.py                    ← Async engine + get_session dependency
│   │   └── init_spatial.sql             ← PostGIS extensions + 5 tables + triggers
│   │
│   ├── models/
│   │   ├── incident.py                   ← Incident, SignalStaging, ResourceUnit ORM
│   │   └── trace.py                      ← AuditTrace, AgentStep ORM
│   │
│   └── schemas/
│       └── pydantic_models.py            ← Settings + 14 Pydantic schemas
│
└── mobile/
    ├── app.json                          ← Expo config with location permissions
    └── src/
        ├── components/
        │   ├── MapOverlay.tsx            ← Incident bubbles + 200 m user circle
        │   └── TerminalLog.tsx           ← Streaming Antigravity trace panel
        ├── hooks/
        │   └── useLocationTracking.ts    ← expo-location GPS hook
        └── screens/
            ├── MapScreen.tsx             ← Full-bleed map + proximity data
            └── SurvivalHub.tsx           ← Terminal log / response plan / report tabs
```

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| **`asyncpg` driver** | Native async Postgres driver — required for SQLAlchemy's async engine to support concurrent FastAPI requests without blocking |
| **`Geography(Point, 4326)`** instead of `Geometry` | PostGIS Geography type performs distance calculations on a real sphere, giving sub-metre accuracy for the 200 m bubble without manual unit conversion |
| **`init_spatial.sql` auto-mounts** in docker-compose | The SQL file is bind-mounted into `docker-entrypoint-initdb.d/` so PostGIS extensions and tables are created automatically on first `docker compose up` |
| **`pydantic-settings`** for config | Reads `.env` at import time; type-validates every env var at startup, failing fast if anything is missing |
| **Soft-delete on traces** | GDPR / data-retention compliance — `redacted=True` + PII-nullify avoids cascading hard deletes while still surfacing the structural trace |
| **ADK graph as separate `graph.py`** | Keeps orchestration topology decoupled from individual agent implementations — makes it easy to swap sequential edges for parallel ones without touching agent classes |

---

## Next Steps (in order)

1. **`cp .env.example .env`** and fill in `GCP_PROJECT`, `GCP_LOCATION`, `DB_URL`, `API_SECRET_KEY`
2. **`docker compose up -d`** — starts PostGIS (auto-initialises schema) + Redis
3. **`pip install -r backend/requirements.txt`** — install Python deps
4. **`uvicorn backend.main:app --reload`** — verify `/health` returns `{"status":"ok"}`
5. Implement `IngestorAgent.run()` using the Vertex AI ADK `LlmAgent` class
6. Wire `graph.py` once the ADK library is confirmed installed (`import google.adk.agents`)
7. Uncomment all `TODO` router includes in `main.py` and `session.py` as each is implemented
8. `cd mobile && npx expo start` to launch the Expo dev server
