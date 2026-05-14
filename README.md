# The Stream

A full-stack monorepo for real-time scrolling visualization of events — historical records today, live news feed in production. Events flow horizontally across a black canvas as independently animated lines ("traps"), distributed across parallel horizontal lanes ("ports").

---

## Architecture overview

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser (client)                      │
│                                                              │
│  StreamCanvas                                                │
│    ├─ useStream        → polls /api/events (Next.js proxy)  │
│    ├─ usePortManager   → allocates/releases lanes            │
│    ├─ useDensity       → controls active lane count + speed  │
│    └─ TrapRenderer ×N  → rAF animation per active trap       │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP GET /api/events
                           ▼
┌──────────────────────────────────────────────────────────────┐
│                  Next.js (Node, port 3000)                    │
│                                                              │
│  App Router — /api/events/route.ts                           │
│    └─ dev mode: serves MOCK_EVENTS in-process                │
│    └─ prod mode: proxies to backend (NEXT_PUBLIC_API_BASE_URL)│
└──────────────────────────┬───────────────────────────────────┘
                           │ HTTP GET /events  (prod only)
                           ▼
┌──────────────────────────────────────────────────────────────┐
│                 FastAPI backend (port 8000/8001)              │
│                                                              │
│  GET /health                                                 │
│  GET /events?limit&offset&category&from_year&to_year         │
│    └─ EventService → EventRepository → Firestore AsyncClient │
└──────────────────────────┬───────────────────────────────────┘
                           │ Firestore SDK (gRPC)
                           ▼
              ┌────────────────────────┐
              │   Google Cloud          │
              │   Firestore (NoSQL)     │
              │   collection: "events"  │
              └────────────────────────┘
                           ▲
              ┌────────────┴───────────┐
              │  Ingestion Worker       │
              │  (on-demand / scheduled)│
              │  gnews / newsdata APIs  │
              └────────────────────────┘
```

### Design decisions

| Decision | Choice | Rationale |
|---|---|---|
| Animation engine | `requestAnimationFrame` (no canvas, no WebGL) | DOM-based traps allow native text rendering with font metrics; complexity does not justify GPU overhead at this element count |
| State management | React refs + local state | Queue and port allocation are mutation-heavy and do not need to trigger re-renders on every operation; `useRef` avoids stale closures without Zustand overhead |
| Data fetching | TanStack Query (`fetchQuery` imperatively) | Polling logic is queue-driven, not lifecycle-driven; imperative fetch gives full control over when to request next batch |
| Config validation | Zod at module load | Fails fast at startup; typed `AppConfig` propagates through the entire codebase without runtime casting |
| Environment injection | Explicit `process.env.NEXT_PUBLIC_*` references | Turbopack/webpack static analysis requires individual property accesses; passing `process.env` as a whole object yields `undefined` on the client |
| Database | Firestore | Serverless, horizontally scalable; supports composite indexes for multi-field filtering |

---

## Repository structure

```
cyberpunk_gui/
├── backend/                  FastAPI service + worker
│   ├── api/                  Route definitions and DI
│   ├── core/                 Settings (pydantic-settings)
│   ├── models/               Pydantic domain models
│   ├── repositories/         Firestore data access layer
│   ├── services/             Business logic
│   ├── workers/              Ingestion worker (news → Firestore)
│   ├── scripts/              Seed utility (JSON → Firestore)
│   ├── main.py               FastAPI app entrypoint
│   ├── requirements.txt
│   └── Dockerfile            Multi-stage (builder + runner)
├── frontend/                 Next.js 16 application
│   ├── src/
│   │   ├── app/              App Router pages, layouts, API routes
│   │   ├── components/       StreamCanvas, TrapRenderer
│   │   ├── hooks/            useStream, usePortManager, useDensity, useScreenSize
│   │   └── lib/              config.ts, api.ts, ports.ts, mock-events.ts
│   ├── Dockerfile            Multi-stage (deps + builder + runner/standalone)
│   └── next.config.ts
└── docker-compose.yml        Orchestration for all services
```

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Docker + Compose | 24+ | Container orchestration |
| Node.js | 20+ | Frontend local dev |
| Python | 3.12+ | Backend local dev |
| Google Cloud SDK | any | ADC credentials for Firestore |
| GCP project | — | Firestore in Native mode enabled |

---

## Quick start

### Local development (without Docker)

**Backend**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                 # fill GOOGLE_CLOUD_PROJECT
gcloud auth application-default login
uvicorn main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
# .env.local is already present in the repo (NEXT_PUBLIC_API_BASE_URL=http://localhost:3000/api)
# In dev mode the frontend uses its own mock API route — no backend required
npm run dev
```

The frontend mock route (`/api/events`) serves 30 built-in historical events and requires no backend connection for local development.

### Docker Compose (full stack)

```bash
# Ensure ADC credentials exist at %APPDATA%/gcloud/application_default_credentials.json
docker compose up --build
```

| Service | Internal port | Host port | URL |
|---|---|---|---|
| backend | 8000 | 8001 | http://localhost:8001 |
| frontend | 3000 | 3000 | http://localhost:3000 |

The frontend container depends on the backend health check passing before it starts.

### Ingestion worker (on-demand)

```bash
# Requires NEWS_API_KEY in backend/.env
docker compose --profile worker run --rm worker
```

---

## Service configuration

Each service has its own configuration surface. See the respective README for full variable reference:

- [`backend/README.md`](backend/README.md) — environment variables, API reference, Firestore indexes
- [`frontend/README.md`](frontend/README.md) — `NEXT_PUBLIC_*` variables, animation tuning, Docker build args

---

## Production deployment notes

- The backend Dockerfile produces a minimal Python 3.12-slim image running as a non-root `appuser` (UID 1001).
- The frontend Dockerfile uses Next.js `standalone` output: the runner image contains only `server.js` and the static assets — no `node_modules` in production.
- `NEXT_PUBLIC_*` variables are baked into the Next.js client bundle at build time via `docker build --build-arg`. They cannot be changed at container runtime without rebuilding the image.
- Firestore access requires either Application Default Credentials (mounted as a volume in Compose) or a Workload Identity binding when running on GCP infrastructure.
- Composite Firestore indexes are required for any query combining `category` or `year` filters with `order_by("year")`. See `backend/README.md` for the index specification.
