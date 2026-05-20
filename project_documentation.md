# CIRO: Crisis Intelligence & Response Orchestrator
**Complete Project Documentation & Architecture Guide**

## System Overview
CIRO is an Agentic AI platform designed to ingest multi-source crisis signals (social media, weather data, civilian reports, maps), detect emerging situations, and autonomously coordinate a tactical response. 

The system relies on a **Vertex AI / Gemini 1.5** pipeline for reasoning, a **PostGIS** spatial database for geographic indexing, and a **React Native (Expo)** mobile application for the ground-commander view.

---

## 1. Centralized External Data Ingestion
To connect "real-world" APIs (Google Maps, Weather APIs, Social Feeds) without causing schema mismatches or breaking the database, CIRO uses a **Universal Ingestion Schema**.

### How it works:
1. **`backend/services/external_connectors.py`**: This centralized hub contains isolated functions that fetch data from external APIs.
2. **Normalization**: The raw JSON payload from any external API is dropped completely intact into the `raw_data` field of a `SignalCreate` Pydantic model. 
3. **Database Insertion**: The API endpoint (`POST /api/v1/signals/ingest`) writes this to the `signals_staging` table. Because `raw_data` is a `JSONB` column, there is **zero risk of schema mismatch**. The database simply stores the raw payload.

---

## 2. Agentic AI Pipeline Logic
Once a signal is ingested, the system fires a background task (`backend/agents/graph.py`) that orchestrates the **Agent Development Kit (ADK)** pipeline. The agents are designed to be highly efficient, passing context sequentially.

### Step 1: The Ingestor Agent (`ingestor.py`)
- **Role**: Unstructured Data Parsing.
- **Logic**: Reads the raw JSON from the staging table and uses **Gemini 1.5 Flash** to extract the `event_type`, `severity_score`, and `title`. 
- **Spatial Deduplication**: Uses PostGIS `ST_DWithin` to check if there is an active incident within a 5km radius. If yes, it merges the signal to prevent duplicates. If no, it creates a new `Incident` record.

### Step 2: The Skeptic Agent (`skeptic.py`)
- **Role**: Verification & Spam Prevention.
- **Logic**: Reads the incident and evaluates its credibility. It calculates a `confidence_score` based on source credibility and cross-verification. If the confidence drops below a threshold (e.g., 0.3), the incident is marked `is_active = False` (False Positive).

### Step 3: The Oracle Agent (`oracle.py`)
- **Role**: Predictive Propagation.
- **Logic**: Only runs for verified, active incidents. Uses **Gemini 1.5 Pro** to analyze the incident type and location, generating a predictive GeoJSON `impact_zone` (e.g., simulating how a flood will spread based on topography, though simplified for the hackathon).

### Step 4: The Tactician Agent (`tactician.py`)
- **Role**: Resource Allocation.
- **Logic**: Analyzes the incident severity and distance to available assets. It creates a deployment strategy, generating a `tactical_plan` JSON payload specifying exactly which `ResourceUnit` IDs need to be dispatched.

### Step 5: Action Simulator (`simulator.py`)
- **Role**: Physical State Execution.
- **Logic**: Parses the Tactician's plan and physically updates the `availability_status` of the requested `ResourceUnit` rows in the database to `en_route`.

> [!NOTE]
> **Audit Trace**: Every single agent step, including their internal reasoning, prompts, and latency, is logged immutably to the `agent_steps` table.

---

## 3. The Mobile Frontend (React Native / Expo)
The ground-commander UI is designed to visualize the backend state dynamically.

- **MapScreen** (`mobile/src/screens/MapScreen.tsx`): 
  - Renders the map and the 200m survival bubble using `useLocationTracking()`.
  - Dynamically draws GeoJSON polygons for incident impact zones.
  - Tapping a polygon opens the **Response Plan Viewer** which displays the Tactician's generated resource deployment.
- **SignalReportForm** (`mobile/src/components/SignalReportForm.tsx`): 
  - Accessible via the ⚠ FAB on the Map.
  - Submits manual reports directly to the ingestion API, proving the end-to-end data flow.
- **TerminalLog** (`mobile/src/components/TerminalLog.tsx`): 
  - Submits polling requests to the `GET /api/v1/traces/{id}/steps` endpoint.
  - Maps the backend `AgentStep` logs into a real-time, typewriter-style UI, proving the AI reasoning to the judges.

---

## 4. Deployment & Live Database Readiness
Because of the decoupled architecture:
1. **The API won't break**: Unrecognized JSON fields from external APIs are safely swallowed by the `JSONB` staging column.
2. **The Frontend won't break**: The `MapScreen` uses strict typing and fallback states. If an incident lacks an `impact_zone`, the polygon simply won't render, without crashing the app.
3. **The Agents won't break**: Gemini structured outputs (`Pydantic` models) guarantee the LLM response always conforms to the expected Python schema, eliminating parse errors.

To connect real-world APIs, simply add their fetching logic to `external_connectors.py` and schedule them to run asynchronously.
