# CIRO — Crisis Intelligence & Response Orchestrator

> **Hackathon Submission** · Google Antigravity · Agentic AI · Pakistan Urban Crisis Management

---

## What is CIRO?

CIRO is an **Agentic AI system** that ingests fragmented, noisy crisis signals from multiple sources — social media posts (including Urdu/Roman script), weather APIs, and traffic data — and autonomously detects emerging urban crises, plans coordinated responses, simulates their execution, and visualizes the outcome in real time.

**The core problem it solves:** Metropolitan areas like Islamabad, Lahore, and Karachi generate thousands of crisis signals daily across social media, weather services, and traffic systems. These signals are siloed. No system connects them, reasons about them, and acts on them in real time. CIRO does.

---

## The Example Scenario (Hackathon Judging Flow)

This is the exact scenario the system is built to handle:

**Input Signals:**
| Source | Signal |
|---|---|
| Social Media | `"G-10 mein pani bhar gaya hai, gaariyan phans gayi hain"` (Urdu) |
| Social Media | `"Flash flood happening at George Town for past 30 mins"` (English) |
| Weather API | Open-Meteo: precipitation = 68mm, wind = 42km/h |
| Traffic API | Severe congestion spike on G-10 Main Boulevard |

**CIRO Output:**
| Field | Value |
|---|---|
| Detected Situation | Urban flooding — G-10 / George Town, Islamabad |
| Confidence | HIGH (95%) |
| Impact | Traffic blocked · Vehicles stranded · Flood expanding at 2.5 m/s |
| Actions | Redirect traffic via Margalla Road · Dispatch WR-ALPHA-1 Water Rescue |
| Simulated Execution | Route updated on map · Alert on 4 channels · Ticket TKT-XXXXX created |
| Outcome | Congestion reduced · 2 units dispatched ETA 8 mins · 75% impact reduction |

**To trigger this scenario in the app:** Open the **COMS tab** → tap `⚡ RUN DEMO SCENARIO`.

---

## Project Structure

```
Hackathon/
├── backend/                  # FastAPI + Python AI backend
│   ├── agents/               # 5 Antigravity AI agents
│   │   ├── ingestor.py       # Signal parsing (Gemini 1.5 Flash)
│   │   ├── skeptic.py        # Verification + weather cross-reference
│   │   ├── oracle.py         # Predictive impact zone (Gemini 1.5 Pro)
│   │   ├── tactician.py      # Resource allocation
│   │   └── graph.py          # Pipeline orchestrator
│   ├── api/                  # REST API endpoints
│   │   ├── signals.py        # Signal ingestion
│   │   ├── proximity.py      # 200m geo-bubble queries
│   │   ├── traces.py         # Agent trace retrieval
│   │   ├── simulation.py     # Action simulation + tickets + alerts
│   │   └── demo.py           # Hackathon demo scenario endpoint
│   ├── services/
│   │   ├── external_apis.py  # Open-Meteo weather fetcher
│   │   ├── external_connectors.py  # Centralized API hub
│   │   └── simulator.py      # Resource dispatch executor
│   ├── models/               # SQLAlchemy ORM models
│   │   ├── incident.py       # Incident, ResourceUnit, SignalStaging
│   │   └── trace.py          # AuditTrace, AgentStep
│   ├── schemas/
│   │   └── pydantic_models.py  # All Pydantic request/response schemas
│   ├── core/
│   │   └── config.py         # Centralized settings (pydantic-settings)
│   ├── db/
│   │   └── session.py        # Async PostgreSQL engine + session factory
│   ├── scripts/
│   │   └── seed_mock_data.py # Pakistani city mock data seeder
│   └── main.py               # FastAPI app factory
├── mobile/                   # React Native (Expo) mobile app
│   ├── app/
│   │   ├── _layout.tsx       # Root layout
│   │   └── (tabs)/           # Tab navigation
│   │       ├── index.tsx     # → MapScreen
│   │       ├── coms.tsx      # → ComsScreen
│   │       ├── logs.tsx      # → LogsScreen
│   │       └── bio.tsx       # → SimulationScreen
│   └── src/
│       ├── screens/          # Full screen components
│       ├── components/       # Reusable UI components
│       ├── hooks/            # useLocationTracking
│       └── core/             # theme.ts, config.ts
├── tests/                    # Agent unit tests
├── docker-compose.yml        # PostgreSQL + PostGIS container
├── .env                      # Environment variables
└── README.md                 # This file
```

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| AI Orchestration | **Google Antigravity / Vertex AI** | Multi-agent pipeline execution |
| LLM | **Gemini 1.5 Flash** | Signal parsing, verification, allocation |
| LLM | **Gemini 1.5 Pro** | Predictive impact zone generation |
| Backend | **FastAPI (Python 3.11)** | Async REST API |
| ORM | **SQLAlchemy (Async)** | Database abstraction |
| Database | **PostgreSQL + PostGIS** | Spatial incident storage |
| Mobile | **React Native + Expo** | Cross-platform mobile app |
| Maps | **React Native Maps** | Tactical map visualization |
| Weather | **Open-Meteo API** | Real-time weather data (no API key needed) |
| Containerization | **Docker** | Local infrastructure |

---

## Frontend — Mobile App (React Native / Expo)

The mobile app is a **tactical command interface** for ground commanders and first responders. It is built with a dark-mode, monospace "operations terminal" aesthetic designed for high-stress readability.

### Navigation — 4 Tabs

```
[ 🗺 MAP ] [ 📡 COMS ] [ 📟 LOGS ] [ ⚡ SIM ]
```

---

### Tab 1: MAP Screen (`src/screens/MapScreen.tsx`)

The primary situational awareness view. Shows all active incidents on a dark tactical map.

**Features:**
- **200m Survival Bubble** — a colored circle around your GPS position:
  - 🟢 Green = No threats nearby (CLEAR)
  - 🟡 Yellow = Incidents detected but unverified (VERIFYING)
  - 🔴 Red = Active confirmed threat within 200m (DANGER)
- **Incident Marker Pins** — emoji pins (🌊🔥⚠️) at each incident's GPS location. Tap to open the incident detail panel.
- **Impact Zone Polygons** — semi-transparent GeoJSON polygons showing the predicted flood/fire spread area (generated by Oracle Agent).
- **Traffic Reroute Simulation** — tap `↻ REROUTE` or the "Simulate Traffic Reroute" button inside the incident card. A cyan dashed polyline appears on the map showing the alternate route.
- **City Search & Jump** — tap `🔍 SEARCH INCIDENT / CITY` to open the search panel:
  - **Quick Jump** buttons: Islamabad, Lahore, Karachi, Rawalpindi, Peshawar
  - **Text search** by incident title or event type
  - Tap any result to fly the map to that incident and open its detail panel
- **Deep-link Navigation** — when you tap an incident in the LOGS or COMS tab, the app navigates to the MAP tab and automatically flies to that exact incident location.
- **Collapsible Terminal** — drag-handle at the bottom expands/collapses the live Antigravity agent trace log directly on the map.
- **Report Anomaly FAB** (`+` button) — opens the signal submission form. Submit any crisis signal directly from the field.

**How GPS fly-to works:**
When navigating from another tab, the map receives `lat`, `lon`, and `incidentId` as URL params via Expo Router. The `useEffect` hook watches these params and calls `mapRef.current?.animateToRegion(...)` with a 1.2-second smooth animation.

---

### Tab 2: COMS Screen (`src/screens/ComsScreen.tsx`)

The **Communications & Active Threats** tab. Shows all current incidents and system protocols.

**Features:**
- **⚡ RUN DEMO SCENARIO button** (top, cyan) — triggers the exact hackathon example:
  - Sends `POST /api/v1/demo/scenario` with the Urdu/English G-10 flood signal
  - A bottom sheet modal slides up showing every judging rubric field:
    - Detected Situation · Confidence · Event Type
    - Explanation (multi-source fusion reasoning)
    - Impact list
    - Recommended Actions
    - Simulated Execution (route, alert channels, ticket ID, units)
    - Outcome + estimated impact reduction %
  - **Works fully offline** — if backend is unreachable, shows a pre-built deterministic mock
- **Active Anomalies** — list of `IncidentCard` components. Each card shows:
  - Event type icon, title, severity level badge
  - Distance from your location, ETA chips, status (ACTIVE/VERIFYING)
  - Animated severity trend bar
  - **Tap any card** → navigates to MAP tab focused on that incident
- **Agent Ticker** — scrolling marquee at top showing live agent pipeline status
- **System Protocols grid** — quick links to MAP, Agent Logs, SIM
- **Pull-to-refresh** — fetches latest incidents from the backend API

---

### Tab 3: LOGS Screen (`src/screens/LogsScreen.tsx`)

The **Antigravity Agent Trace terminal**. Shows the live reasoning steps of every agent in real time.

**Features:**
- **Live Agent Thought Stream** — color-coded by agent:
  - `[INGESTOR]` — Cyan
  - `[SKEPTIC]` — Yellow
  - `[ORACLE]` — Purple
  - `[TACTICIAN]` — Red
  - `[SIMULATOR]` — Green
  - Each thought shows the agent's action, timestamp, and latency badge (e.g., `1240ms`)
- **Polls every 5 seconds** — fetches `GET /api/v1/traces?limit=1` then `GET /api/v1/traces/{id}/steps`
- **DETECTED INCIDENTS list** — below the terminal, shows all incidents with their confidence scores
  - Each row has a `›` arrow — **tap any incident to navigate to MAP tab** focused on that location
- **VIEW FULL TRACE link** — shows the trace UUID for audit reference
- **Falls back to demo data** when backend is unreachable

---

### Tab 4: SIM Screen (`src/screens/SimulationScreen.tsx`)

The **Action Simulation & Outcome Visualization** tab. This directly satisfies Hackathon Requirements 5 and 6.

**Features:**
- **Incident Selector** — horizontal scrollable chip selector for the 4 Pakistani city incidents (G-10 Flood, Lahore Fire, Karachi Blockage, Liberty Flood)
- **⚡ RUN FULL SIMULATION button** — calls `POST /api/v1/simulate/run/{incident_id}` and displays:
  - **Before / After Comparison table:**
    | Metric | Before | After |
    |---|---|---|
    | Resources Deployed | 0 units | 2 units dispatched |
    | Traffic Status | BLOCKED | REROUTED |
    | Alerts Issued | 0 | 1 broadcast (4 channels) |
    | Impact Reduction | 0% | 65–85% |
  - **Outcome Summary** — human-readable result paragraph
  - **Emergency Ticket** — ticket ID, status badge, assigned units with call signs and statuses, ETA
  - **Simulated Alert Broadcast** — full alert message + channel badges (PUSH / SMS / SIREN / CIRO_MOBILE)
  - **Traffic Reroute Summary** — blocked route, alternate routes with delay estimates
- **Emergency SOS button** — operator panic button (simulated broadcast)
- **Works offline** — complete deterministic mock for every incident

---

### Key Frontend Components

| Component | File | Purpose |
|---|---|---|
| `AppHeader` | `components/AppHeader.tsx` | Top bar: shield icon + CIRO brand + profile |
| `IncidentCard` | `components/IncidentCard.tsx` | Incident display with severity bar animation |
| `AgentTicker` | `components/AgentTicker.tsx` | Scrolling marquee of live agent statuses |
| `SignalReportForm` | `components/SignalReportForm.tsx` | Field signal submission modal |
| `TerminalLog` | `components/TerminalLog.tsx` | Live agent thought stream on map |

---

### Frontend Configuration (`src/core/config.ts`)

```typescript
// Point this to your backend server IP for physical device testing
export const API_URL = process.env.EXPO_PUBLIC_API_URL || "http://127.0.0.1:8000";
```

For physical device testing, set `EXPO_PUBLIC_API_URL` in `mobile/.env` to your laptop's local IP address (e.g., `http://192.168.1.100:8000`).

---

## Backend — FastAPI Server

The backend is an async Python server that handles all AI orchestration, database operations, and REST API exposure.

**Entry point:** `backend/main.py`
**Start command:** `uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000`

### Registered API Routers

| Prefix | File | Description |
|---|---|---|
| `/api/v1/signals` | `api/signals.py` | Signal ingestion — triggers agent pipeline |
| `/api/v1/proximity` | `api/proximity.py` | 200m geo-bubble spatial queries |
| `/api/v1/traces` | `api/traces.py` | Agent trace retrieval for LOGS screen |
| `/api/v1/simulate` | `api/simulation.py` | Action simulation, alerts, tickets, rerouting |
| `/api/v1/incidents` | `api/simulation.py` | Situation report per incident |
| `/api/v1/demo` | `api/demo.py` | Full hackathon scenario endpoint |
| `/health` | `main.py` | Liveness probe |
| `/docs` | FastAPI auto | Swagger UI (interactive API docs) |

---

## API Reference

### Signal Ingestion
```
POST /api/v1/signals/ingest
```
Accepts any raw signal (text, structured JSON, Urdu/English). Stores it in `signals_staging` and fires the 5-agent pipeline as a background task.

**Request body:**
```json
{
  "source_type": "SOCIAL_MEDIA",
  "raw_data": {
    "text": "G-10 mein pani bhar gaya hai, gaariyan phans gayi hain"
  },
  "location": { "lat": 33.6844, "lon": 72.9917 }
}
```
**Response (202 Accepted):**
```json
{
  "trace_id": "uuid-of-audit-trace",
  "signal_id": "uuid-of-signal",
  "status": "queued",
  "message": "Signal queued for LLM extraction."
}
```

### Demo Scenario (Hackathon Judge Flow)
```
POST /api/v1/demo/scenario
```
Runs the complete G-10 Flood example scenario and returns the full judging rubric output.

**Request body:**
```json
{
  "social_signal": "G-10 mein pani bhar gaya hai, gaariyan phans gayi hain",
  "include_weather": true,
  "include_traffic": true,
  "lat": 33.6844,
  "lon": 72.9917
}
```
**Response fields:** `detected_situation`, `confidence`, `impact[]`, `recommended_actions[]`, `agent_trace[]`, `simulated_execution`, `outcome`, `before_after`

### Full Simulation Run
```
POST /api/v1/simulate/run/{incident_id}
```
Dispatches resources in the DB, generates alert, ticket, and reroute data.

**Response:** `before` state, `after` state, `alert`, `ticket`, `reroute`, `outcome_summary`

### Agent Trace Retrieval
```
GET /api/v1/traces?limit=10&offset=0
GET /api/v1/traces/{trace_id}/steps
```
Returns the full reasoning log for any pipeline run — used by the LOGS screen.

### Proximity / 200m Bubble
```
GET /api/v1/proximity/sync?lat=33.68&lon=72.99&radius_m=200
```
Returns all active incidents within the given radius with distance in meters.

### Situation Report
```
GET /api/v1/incidents/{incident_id}/situation-report
```
Returns a human-readable AI analysis: Skeptic + Oracle reasoning combined.

---

## Agentic Workflow — The 5-Agent Pipeline

The pipeline is defined in `backend/agents/graph.py` and runs as a FastAPI `BackgroundTask`.

```
Signal Received
      │
      ▼
┌─────────────────────────────────────────────────────────┐
│  1. INGESTOR AGENT  (Gemini 1.5 Flash)                  │
│     Input:  raw_data JSONB (any language/format)        │
│     Action: Extract event_type, severity, lat/lon       │
│     Output: Incident record created/merged in DB        │
│     Key:    5km spatial dedup (ST_DWithin)              │
│             Urdu/English prompt with Pakistani examples  │
└────────────────────────┬────────────────────────────────┘
                         │ incident_id
                         ▼
┌─────────────────────────────────────────────────────────┐
│  2. SKEPTIC AGENT  (Gemini 1.5 Flash)                   │
│     Input:  Incident + all related signals              │
│     Action: Evaluate credibility & consensus            │
│             For FLOOD/STORM: calls Open-Meteo API       │
│             Cross-references live precipitation data    │
│     Output: confidence_score adjusted ± delta           │
│             status → active | verifying | false_positive│
└────────────────────────┬────────────────────────────────┘
                         │ Only if is_active = True
                         ▼
┌─────────────────────────────────────────────────────────┐
│  3. ORACLE AGENT  (Gemini 1.5 Pro)                      │
│     Input:  Verified incident (event_type, severity)    │
│     Action: Predict physical propagation                │
│     Output: spread_velocity_mps, time_to_peak_mins      │
│             future_polygon_geojson (impact zone)        │
│             Written to incident.predicted_evolution     │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  4. TACTICIAN AGENT  (Gemini 1.5 Flash)                 │
│     Input:  Incident + ResourceUnits within 5km         │
│     Action: Resource-to-Risk mapping                    │
│             Ethical prioritization with justification   │
│     Output: AllocationPlan with:                        │
│             - assigned_resource_ids[]                   │
│             - deployment_strategy (text)                │
│             - priority_level (High/Medium/Low)          │
│             Written to incident.tactical_plan           │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  5. SIMULATOR  (Pure Python)                            │
│     Input:  tactical_plan.assigned_resource_ids         │
│     Action: UPDATE resource_units SET status='en_route' │
│     Output: AgentStep logged, AuditTrace → 'completed'  │
└─────────────────────────────────────────────────────────┘
```

**Every step is immutably logged to `AgentStep` table** — visible in the LOGS screen.

### Agent Trace Schema
Each `AgentStep` stores:
- `agent_name` — which agent ran
- `step_index` — 0=Ingestor, 1=Skeptic, 2=Oracle, 3=Tactician, 4=Simulator
- `llm_prompt` — exact prompt sent to Gemini
- `llm_response` — raw structured JSON response
- `thought_process` — chain-of-thought reasoning steps
- `confidence_before / after / delta` — how confidence changed
- `latency_ms` — execution time

---

## Database Schema

PostgreSQL + PostGIS. Auto-created on startup via `init_db()`.

### `incidents` table
| Column | Type | Description |
|---|---|---|
| `id` | UUID PK | Unique identifier |
| `event_type` | TEXT | FLOOD / FIRE / CIVIL / EARTHQUAKE etc. |
| `severity` | INT (1–5) | 1=Minimal, 5=Catastrophic |
| `confidence_score` | FLOAT | 0.0–1.0, updated by Skeptic |
| `title` | TEXT | Human-readable title from Ingestor |
| `location` | Geography(Point) | PostGIS spatial point (SRID 4326) |
| `is_active` | BOOL | False if Skeptic deems false_positive |
| `predicted_evolution` | JSONB | Oracle output (spread, polygon, TTI) |
| `tactical_plan` | JSONB | Tactician output (resources, strategy) |
| `created_at` | TIMESTAMPTZ | Auto |

### `signals_staging` table
Raw signals before processing.
| Column | Type | Description |
|---|---|---|
| `id` | UUID PK | — |
| `source_type` | TEXT | SOCIAL_MEDIA / WEATHER / TRAFFIC / MANUAL |
| `raw_data` | JSONB | Original payload — never modified |
| `location` | Geography(Point) | Source location if known |
| `processed` | BOOL | Set True after Ingestor runs |
| `incident_id` | UUID FK | Links to the resolved Incident |
| `trace_id` | UUID FK | Links to AuditTrace |

### `resource_units` table
Emergency resources (ambulances, fire trucks, water rescue teams).
| Column | Type | Description |
|---|---|---|
| `id` | UUID PK | — |
| `unit_type` | TEXT | AMBULANCE / FIRE_TRUCK / WATER_RESCUE / POLICE |
| `call_sign` | TEXT | e.g., `WR-ALPHA-1` |
| `availability_status` | TEXT | available / en_route / deployed |
| `current_loc` | Geography(Point) | Current GPS location |
| `capacity` | INT | Number of personnel/units |

### `audit_traces` table
One per signal submission. Links everything together.
| Column | Type | Description |
|---|---|---|
| `id` | UUID PK | Trace ID returned on signal ingest |
| `signal_id` | UUID FK | The triggering signal |
| `status` | TEXT | running / completed / failed |
| `redacted` | BOOL | For PII compliance |

### `agent_steps` table
Immutable log of every agent reasoning step.
| Column | Type | Description |
|---|---|---|
| `id` | UUID PK | — |
| `trace_id` | UUID FK | Parent AuditTrace |
| `step_index` | INT | 0–4 (order in pipeline) |
| `agent_name` | TEXT | ingestor / skeptic / oracle / tactician / simulator |
| `llm_prompt` | TEXT | Exact prompt sent |
| `llm_response` | TEXT | Raw LLM output |
| `thought_process` | JSONB | Chain-of-thought steps |
| `confidence_before/after/delta` | FLOAT | Confidence tracking |
| `latency_ms` | INT | Execution time |
| `error` | TEXT | Set if agent failed |

---

## How to Run

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Docker Desktop
- A Google Cloud Project with **Vertex AI API** enabled
- GCP Application Default Credentials (ADC) configured

### Step 1 — Environment Setup

Create `.env` in the project root:
```env
# Google Cloud
GCP_PROJECT=your-gcp-project-id
GCP_LOCATION=us-central1

# Database (Docker default — no change needed)
DB_URL=postgresql+asyncpg://ciro:ciro_secret@localhost:5432/ciro_db

# Open-Meteo (no key needed)
OPENMETEO_API_URL=https://api.open-meteo.com/v1/forecast

# Debug mode
DEBUG=true
```

Create `mobile/.env`:
```env
# For physical device testing — replace with your machine's local IP
EXPO_PUBLIC_API_URL=http://192.168.1.100:8000
```

### Step 2 — Start Infrastructure (Docker)
```bash
docker compose up -d
```
This starts PostgreSQL 15 + PostGIS. PostGIS extension and tables are auto-created on first backend startup.

### Step 3 — Backend Setup & Start
```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Mac/Linux)
source venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Seed the database with Pakistani city mock data
python -m backend.scripts.seed_mock_data

# Start the FastAPI server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

**Verify backend is running:**
- Open `http://localhost:8000/docs` for the interactive Swagger UI
- Open `http://localhost:8000/health` — should return `{"status": "ok"}`

### Step 4 — Mobile App Setup & Start
```bash
cd mobile
npm install
npx expo start
```
- Press `w` for web browser
- Scan QR code with Expo Go app on your phone
- Press `a` for Android emulator / `i` for iOS simulator

### Step 5 — Seed Verify (Optional)
```bash
python -c "from backend.core.config import settings; print(settings.OPENMETEO_API_URL)"
# Should print: https://api.open-meteo.com/v1/forecast
```

### Step 6 — Run the Demo Scenario
```bash
# Via curl
curl -X POST http://localhost:8000/api/v1/demo/scenario \
  -H "Content-Type: application/json" \
  -d '{"social_signal": "G-10 mein pani bhar gaya hai", "include_weather": true, "include_traffic": true}'

# Or via the app: COMS tab → ⚡ RUN DEMO SCENARIO button
```

---

## Assumptions & Design Decisions

| Assumption | Rationale |
|---|---|
| Open-Meteo instead of OpenWeather | No API key required. Better for hackathon portability. |
| PostGIS for spatial queries | Allows true metre-accurate `ST_DWithin` proximity — not approximations |
| JSONB `raw_data` column | Ingests any API schema without migration risk |
| 5km deduplication radius | Prevents duplicate incidents from the same event area |
| Gemini 1.5 Flash for Ingestor/Skeptic/Tactician | Cost-efficient for high-frequency tasks |
| Gemini 1.5 Pro for Oracle | Complex spatial GeoJSON reasoning requires stronger model |
| Immutable `AgentStep` logs | Full audit trail — judges can see every LLM prompt/response |
| Frontend offline mocks | Demo doesn't break if backend is unreachable during presentation |
| `EXPO_PUBLIC_API_URL` env var | Works on emulator (`localhost`) and physical device (LAN IP) |

---

## Hackathon Requirements Coverage

| Requirement | Status | Where |
|---|---|---|
| Multi-Source Input | ✅ | Signals API + Ingestor (Urdu/English) + Open-Meteo + Traffic |
| Event Detection | ✅ | Ingestor clustering + 5km ST_DWithin dedup |
| Reasoning & Analysis | ✅ | Skeptic (cross-ref) + Oracle (prediction) + Situation Report API |
| Action Planning | ✅ | Tactician + `/api/v1/simulate/alert` + `/api/v1/simulate/reroute` |
| Action Simulation | ✅ | Simulator (DB dispatch) + `/api/v1/simulate/run` (ticket + alert + route) |
| Outcome Visualization | ✅ | SIM tab before/after table + LOGS terminal + MAP polygons |
| Agentic Workflow | ✅ | 5-agent pipeline with full trace logging — visible in LOGS tab |
