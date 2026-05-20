-- =============================================================================
-- CIRO — PostGIS Spatial Database Initialisation
-- =============================================================================
-- Run once against a fresh PostgreSQL database to enable spatial extensions
-- and create the foundational table schema.
--
-- Execution:
--   psql -U <user> -d <dbname> -f init_spatial.sql
--
-- Prerequisites:
--   - PostgreSQL 14+
--   - PostGIS 3.x extension installed on the server
-- =============================================================================


-- ---------------------------------------------------------------------------
-- 1. Enable Extensions
-- ---------------------------------------------------------------------------

CREATE EXTENSION IF NOT EXISTS postgis;          -- core spatial types & functions
CREATE EXTENSION IF NOT EXISTS postgis_topology; -- optional: topology support
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";      -- UUID generation (uuid_generate_v4)
CREATE EXTENSION IF NOT EXISTS btree_gist;       -- GiST index support for exclusion constraints


-- ---------------------------------------------------------------------------
-- 2. incidents — core crisis event records
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS incidents (
    id              UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type      TEXT        NOT NULL,                    -- e.g. 'FLOOD', 'FIRE', 'EARTHQUAKE'
    severity        SMALLINT    NOT NULL CHECK (severity BETWEEN 1 AND 5),
    title           TEXT        NOT NULL,
    description     TEXT,
    location        GEOGRAPHY(Point, 4326) NOT NULL,         -- WGS-84 point geometry
    affected_radius FLOAT,                                   -- metres
    started_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ,
    is_active       BOOLEAN     NOT NULL DEFAULT TRUE,
    confidence      FLOAT       CHECK (confidence BETWEEN 0.0 AND 1.0),
    source          TEXT,                                    -- originating data source
    tactical_plan   JSONB,                                   -- AllocationPlan from TacticianAgent
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Spatial index for fast ST_DWithin / ST_Intersects queries
CREATE INDEX IF NOT EXISTS idx_incidents_location
    ON incidents USING GIST (location);

-- Partial index — only active incidents (most frequent query pattern)
CREATE INDEX IF NOT EXISTS idx_incidents_active
    ON incidents (is_active) WHERE is_active = TRUE;


-- ---------------------------------------------------------------------------
-- 3. signals_staging — raw ingested signals before pipeline processing
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS signals_staging (
    id              UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_type     TEXT        NOT NULL,   -- 'IOT', 'SOCIAL', 'OFFICIAL', 'SATELLITE'
    raw_data        JSONB       NOT NULL,
    location        GEOGRAPHY(Point, 4326),
    received_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed       BOOLEAN     NOT NULL DEFAULT FALSE,
    trace_id        UUID        REFERENCES audit_traces(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_signals_staging_processed
    ON signals_staging (processed) WHERE processed = FALSE;

CREATE INDEX IF NOT EXISTS idx_signals_staging_location
    ON signals_staging USING GIST (location);


-- ---------------------------------------------------------------------------
-- 4. audit_traces — Antigravity decision-trace log
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS audit_traces (
    id              UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id     UUID        REFERENCES incidents(id) ON DELETE CASCADE,
    pipeline_run_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status          TEXT        NOT NULL DEFAULT 'running',  -- running|completed|failed
    redacted        BOOLEAN     NOT NULL DEFAULT FALSE,
    metadata        JSONB
);

CREATE INDEX IF NOT EXISTS idx_audit_traces_incident
    ON audit_traces (incident_id);


-- ---------------------------------------------------------------------------
-- 5. agent_steps — per-step trace entries within a pipeline run
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS agent_steps (
    id              UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    trace_id        UUID        NOT NULL REFERENCES audit_traces(id) ON DELETE CASCADE,
    step_index      SMALLINT    NOT NULL,
    agent_name      TEXT        NOT NULL,   -- 'ingestor', 'skeptic', 'oracle', 'tactician'
    input_payload   JSONB,
    output_payload  JSONB,
    llm_prompt      TEXT,
    llm_response    TEXT,
    tool_calls      JSONB,
    latency_ms      INTEGER,
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_steps_trace
    ON agent_steps (trace_id, step_index);


-- ---------------------------------------------------------------------------
-- 6. resource_units — deployable response assets
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS resource_units (
    id                  UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    unit_type           TEXT        NOT NULL,   -- 'AMBULANCE', 'FIRE_TRUCK', 'HELICOPTER'
    call_sign           TEXT        UNIQUE NOT NULL,
    location            GEOGRAPHY(Point, 4326),
    availability_status TEXT        NOT NULL DEFAULT 'available', -- available|deployed|offline
    capacity            JSONB,                  -- e.g. {"personnel": 4, "equipment": [...]}
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resource_units_location
    ON resource_units USING GIST (location);

CREATE INDEX IF NOT EXISTS idx_resource_units_status
    ON resource_units (availability_status);


-- ---------------------------------------------------------------------------
-- 7. Utility: auto-update `updated_at` via trigger
-- ---------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply trigger to tables that carry an updated_at column
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['incidents', 'resource_units']
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at
             BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();',
            tbl, tbl
        );
    END LOOP;
END;
$$;
