# Backend — The Stream API

FastAPI service that exposes a paginated, filterable read endpoint over a Firestore collection of event documents ("traps"). Also contains an optional ingestion worker that pulls headlines from third-party news APIs and writes normalized documents to Firestore.

---

## Technology stack

| Component | Library / version | Role |
|---|---|---|
| HTTP framework | FastAPI 0.136 | Async ASGI app, OpenAPI docs auto-generated |
| Runtime | Uvicorn 0.46 | ASGI server |
| Validation | Pydantic 2.13 | Request/response models, settings |
| Settings | pydantic-settings | `.env` file loading + type coercion |
| Database client | `google-cloud-firestore` 2.27 | Async Firestore SDK |
| HTTP client (worker) | httpx 0.28 | Async calls to news APIs |
| Python | 3.12 | Minimum required version |

---

## Project structure

```
backend/
├── main.py                   App factory: lifespan, CORS, router registration
├── core/
│   └── config.py             Settings class (pydantic-settings)
├── api/
│   ├── routes.py             HTTP route handlers
│   └── dependencies.py       FastAPI dependency injection wiring
├── models/
│   └── domain.py             TrapResponse (API model), TrapDocument (Firestore model)
├── repositories/
│   └── firestore_repo.py     EventRepository — all Firestore I/O
├── services/
│   └── event_service.py      EventService — business logic boundary
├── workers/
│   └── ingestion.py          News ingestion worker (gnews / newsdata)
├── scripts/
│   └── seed_firestore.py     CLI seeding utility (JSON → Firestore)
├── requirements.txt
├── Dockerfile
├── .env.example
└── validate_json.py          JSON schema validation helper
```

---

## Application layers

```
HTTP request
    │
    ▼
routes.py          — parameter parsing, response_model declaration
    │
    ▼
dependencies.py    — resolves EventService from app.state
    │
    ▼
event_service.py   — thin orchestration layer (extensible for caching, auth checks)
    │
    ▼
firestore_repo.py  — builds Firestore query, streams documents, maps to TrapResponse
    │
    ▼
Firestore AsyncClient (gRPC over HTTPS)
```

The separation between service and repository follows the Repository pattern: the service layer owns business rules (today minimal), the repository owns query construction and document mapping.

---

## Configuration

All variables are read at startup via `core/config.py` (pydantic-settings). The module fails fast with a clear validation error if required vars are missing.

```bash
cp .env.example .env
```

| Variable | Type | Default | Required | Description |
|---|---|---|---|---|
| `GOOGLE_CLOUD_PROJECT` | `str` | — | **yes** | GCP project ID where Firestore lives |
| `FIRESTORE_COLLECTION` | `str` | `events` | no | Firestore collection name |
| `API_HOST` | `str` | `0.0.0.0` | no | Uvicorn bind address |
| `API_PORT` | `int` | `8000` | no | Uvicorn bind port |
| `CORS_ORIGINS` | `str` | `http://localhost:3000` | no | Comma-separated allowed origins (GET only) |
| `NEWS_API_PROVIDER` | `str` | `gnews` | no | `gnews` or `newsdata` |
| `NEWS_API_KEY` | `str` | `""` | worker only | API key for the selected news provider |
| `NEWS_FETCH_INTERVAL_HOURS` | `int` | `6` | no | Informational — scheduler uses this value |
| `NEWS_BATCH_SIZE` | `int` | `50` | no | Max articles fetched per worker run |

> `NEWS_API_KEY` is validated at worker startup, not at API startup. The API can run without a key configured.

---

## API reference

### `GET /health`

Health probe used by Docker Compose `healthcheck` and load balancers.

**Response** `200 OK`
```json
{ "status": "ok" }
```

---

### `GET /events`

Returns a paginated, optionally filtered list of trap documents ordered by `year` descending.

**Query parameters**

| Parameter | Type | Default | Constraints | Description |
|---|---|---|---|---|
| `limit` | `int` | `20` | 1–100 | Number of documents to return |
| `offset` | `int` | `0` | ≥ 0 | Documents to skip (offset pagination) |
| `category` | `str` | — | optional | Exact match filter on `category` field |
| `from_year` | `int` | — | optional | Inclusive lower bound on `year` |
| `to_year` | `int` | — | optional | Inclusive upper bound on `year` |

**Response** `200 OK` — `application/json`

Array of `TrapResponse` objects:

```json
[
  {
    "id": "abc123",
    "label": "Invención",
    "content": "Gutenberg imprime la primera Biblia con tipos móviles...",
    "year": 1455,
    "category": "technology",
    "accent_color": "#0D3D3D",
    "weight": "bold",
    "speed_modifier": 0.8,
    "priority": 1
  }
]
```

**Field reference**

| Field | Type | Description |
|---|---|---|
| `id` | `str` | Firestore document ID |
| `label` | `str` | Short categorical label (e.g., "Invención") |
| `content` | `str` | Main event text shown on screen |
| `year` | `int` | Calendar year of the event |
| `category` | `str` | Semantic category: `technology`, `science`, `politics`, `economy`, `culture`, `health`, `world` |
| `accent_color` | `str` | Hex color `#RRGGBB` — reserved for theming; not used in current white-glow render |
| `weight` | `"normal"` \| `"bold"` | Font weight for the year prefix |
| `speed_modifier` | `float > 0` | Multiplier applied to `NEXT_PUBLIC_BASE_SPEED_PX_PER_SEC`; lower = slower = more prominent |
| `priority` | `int ≥ 1` | Queue sort key — 1 is highest priority, dequeued first |

**Pagination note:** `offset`-based pagination charges Firestore read units for every skipped document. For large collections or high-throughput scenarios, migrate to cursor-based pagination using `start_after()` with the last document snapshot.

---

## Data models

### `TrapResponse` (API-facing)

Exposed via `GET /events`. Validated by Pydantic on write.

```python
class TrapResponse(BaseModel):
    id: str
    label: str
    content: str
    year: int
    category: str
    accent_color: str          # regex: ^#[0-9a-fA-F]{6}$
    weight: Literal["normal", "bold"]
    speed_modifier: float      # gt=0
    priority: int              # ge=1
```

### `TrapDocument` (Firestore-internal)

Written by the repository's `add_events_batch` and the ingestion worker. Includes fields not exposed to clients.

```python
class TrapDocument(BaseModel):
    label: str
    content: str
    year: int
    category: str
    accent_color: str
    weight: Literal["normal", "bold"]
    speed_modifier: float
    priority: int
    timestamp: int             # Unix epoch ms — write time
    status: Literal["pending", "consumed"] = "pending"
```

`status` and `timestamp` are internal lifecycle fields, not returned by the API.

---

## Firestore index requirements

Firestore requires composite indexes for queries that combine filters on different fields with an `order_by` clause. Without the indexes, queries will fail at runtime with a Firestore error that includes a direct link to create the missing index.

**Required composite indexes** (create in Firebase Console → Firestore → Indexes):

| Fields | Order | Required when |
|---|---|---|
| `category` ASC, `year` DESC | — | `category` filter + default ordering |
| `year` ASC, `year` DESC | — | `from_year` or `to_year` range filter + ordering |
| `category` ASC, `year` ASC, `year` DESC | — | `category` + year range combined |

> A single-field index on `year` (descending) is created automatically. The composite ones must be created manually or via `firestore.indexes.json`.

---

## Ingestion worker

`workers/ingestion.py` is a standalone async script that fetches news articles and writes them to Firestore as `TrapDocument` records.

### Execution

```bash
# Direct
python -m workers.ingestion

# Via Docker Compose (on-demand)
docker compose --profile worker run --rm worker
```

### Pipeline

```
news API (gnews or newsdata)
    │
    ▼ raw article JSON
_normalize_gnews / _normalize_newsdata
    │ normalized: {title, content, published_at, category, image}
    ▼
_map_priority(article)   → int 1–3 (image + content length heuristic)
_map_speed(priority)     → float {1→0.8, 2→1.0, 3→1.2}
_parse_year(published_at)→ int (first 4 chars of ISO date)
    │
    ▼
_to_trap_document        → TrapDocument
    │
    ▼
Firestore batch.set()    → collection(FIRESTORE_COLLECTION).document()
```

**Provider support**

| Provider | Base URL | Language param | Category |
|---|---|---|---|
| `gnews` | `https://gnews.io/api/v4/top-headlines` | `lang=es` | defaults to `world` |
| `newsdata` | `https://newsdata.io/api/1/news` | `language=es` | read from article |

**Priority heuristic**

| Condition | Priority | speed_modifier | weight |
|---|---|---|---|
| Has image AND content > 200 chars | 1 | 0.8 | bold |
| Has image OR content > 100 chars | 2 | 1.0 | normal |
| Neither | 3 | 1.2 | normal |

---

## Seeding script

`scripts/seed_firestore.py` populates Firestore from a local JSON file.

```bash
python scripts/seed_firestore.py \
  --file path/to/events.json \
  --project your-project-id \
  --collection events \
  [--dry-run] \
  [--reset]
```

- `--dry-run`: validates the JSON and prints what would be written without touching Firestore
- `--reset`: deletes all existing documents in the collection before writing
- Batch size is capped at 400 operations (Firestore limit per batch is 500; 400 provides headroom)

---

## Docker

### Build

```bash
docker build -t stream-backend ./backend
```

### Multi-stage breakdown

| Stage | Base | Purpose |
|---|---|---|
| `builder` | `python:3.12-slim` | Installs dependencies into `/install` prefix (isolated) |
| `runner` | `python:3.12-slim` | Copies `/install` + source; runs as non-root `appuser` (UID 1001) |

### Environment at runtime

Mount GCP Application Default Credentials:

```bash
docker run \
  -e GOOGLE_CLOUD_PROJECT=my-project \
  -e GOOGLE_APPLICATION_CREDENTIALS=/tmp/gcp_adc.json \
  -v $APPDATA/gcloud/application_default_credentials.json:/tmp/gcp_adc.json:ro \
  -p 8001:8000 \
  stream-backend
```

---

## Local development

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # set GOOGLE_CLOUD_PROJECT
gcloud auth application-default login
uvicorn main:app --reload --port 8000
```

OpenAPI docs available at `http://localhost:8000/docs` once running.
