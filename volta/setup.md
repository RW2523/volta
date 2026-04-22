# Volta setup guide

This guide explains how to run Volta **locally**, with **Docker Compose**, or with a **hybrid** layout (databases in Docker, API/UI on the host). All paths are relative to the **`volta/`** directory unless stated otherwise.

---

## 1. Prerequisites

| Tool | Notes |
|------|--------|
| **Git** | To clone the repository |
| **Python** | **3.11+** recommended for a local virtualenv. The shipped **`Dockerfile`** uses **Python 3.12** for the API image |
| **Node.js** | **20+** (matches the frontend toolchain; see `frontend/package.json`) |
| **Docker** | **Docker Compose v2** for the full baseline stack or for “databases only” |
| **npm** | Comes with Node; used under `frontend/` |

Optional but useful:

- `curl` or a browser for hitting HTTP endpoints
- A WebSocket client if you are debugging raw WS (the UI uses the browser)

---

## 2. Repository layout (what you need to know)

- **`app/main.py`** — FastAPI app factory, CORS, rate-limit middleware, lifespan (DB engine, Alembic upgrade, Qdrant client, knowledge collection).
- **`app/config.py`** — `Settings` loaded from environment and optional **`.env`** file in `volta/` (`pydantic-settings`).
- **`docker-compose.yml`** — Services: `postgres`, `qdrant`, placeholder workers, `backend-api`, `frontend`.
- **`.env.example`** — Template for **`.env`**. Copy and edit; **never commit** `.env`.

---

## 3. Configuration (environment variables)

Create a local env file:

```bash
cd volta
cp .env.example .env
```

Edit `.env` as needed. Below is a concise map of what each area does. **Line-by-line defaults and comments** stay in **`.env.example`**.

### 3.1 Application and HTTP

- **`APP_NAME`**, **`LOG_LEVEL`** — Logging and FastAPI title metadata.
- **`CORS_ORIGINS`** — Comma-separated browser origins allowed to call the API with credentials. Must include your UI origin (e.g. `http://localhost:3000`). Do not use `*` when cookies or credentials are involved.

### 3.2 Sensitive routes and identity

Some routes (exports, uploads, certain rules/review/config mutations) are treated as **sensitive**.

- **`VOLTA_API_TOKEN`** — When set, clients must send the same value via **`Authorization: Bearer …`** or **`X-Volta-Token`** on those routes.
- **`SENSITIVE_REQUIRE_NAMED_ACTOR`** — When **`VOLTA_API_TOKEN`** is unset and this is **true** (default), sensitive routes expect a **non-anonymous** **`X-Volta-Actor`** header so actions are attributable.

Adjust these for **development** vs **production** deliberately.

### 3.3 Rate limits

Sliding-window limits per IP (0 disables that bucket):

- **`RATE_LIMIT_UPLOADS_PER_MINUTE`**
- **`RATE_LIMIT_SEARCH_PER_MINUTE`**
- **`RATE_LIMIT_REVIEW_PER_MINUTE`**

### 3.4 Ports (host)

- **`BACKEND_PORT`** — Host port mapped to the API (default **8000**).
- **`FRONTEND_PORT`** — Host port mapped to Next.js (default **3000**).
- **`POSTGRES_PORT`**, **`QDRANT_HTTP_PORT`**, **`QDRANT_GRPC_PORT`** — Host bindings for data services.

### 3.5 PostgreSQL

- **`POSTGRES_USER`**, **`POSTGRES_PASSWORD`**, **`POSTGRES_DB`** — Credentials and database name for the `postgres` service.
- **`DATABASE_URL`** — **Async** SQLAlchemy URL for the app, typically **`postgresql+asyncpg://…`**.  
  - **Inside Compose**: use the hostname **`postgres`** and port **5432**, as in `.env.example`.  
  - **On your host** talking to Compose-published Postgres: use **`localhost`** and **`POSTGRES_PORT`**.

When **`DATABASE_URL`** is set to PostgreSQL, the API **runs Alembic `upgrade head` on startup** (synchronous migration runner using a sync driver derived from your async URL). You do not need a separate manual migration step for normal bootstrapping.

When the URL is **SQLite** (optional for some tests/setups), the app uses metadata **`create_all`** instead of Alembic in the lifespan path.

### 3.6 Qdrant (vector store)

- **`QDRANT_URL`** — HTTP URL for the Qdrant client (e.g. **`http://qdrant:6333`** in Compose, **`http://localhost:6333`** from the host if you publish that port).

On startup, if a client can be built, the app ensures the configured knowledge collection exists (embedding dimension comes from settings / embedder).

### 3.7 Worker URLs (STT, TTS, LLM, embed, rerank)

Compose ships **placeholder** containers so service names resolve; they do not run real models until you replace images/commands.

- **`STT_SERVICE_URL`**, **`TTS_SERVICE_URL`**, **`LLM_SERVICE_URL`**, **`EMBEDDER_SERVICE_URL`**, **`RERANKER_SERVICE_URL`**

Point these at your real workers when available. Health and feature behavior will reflect reachability.

### 3.8 Review engines (optional)

- **`RULES_ENGINE_URL`**, **`REVIEW_ENGINE_URL`** — Optional external workers for rules/review flows when you wire them in.

### 3.9 Frontend (browser → API)

- **`NEXT_PUBLIC_API_BASE`** — Base URL the **browser** uses for REST and derived WebSocket scheme/host (e.g. **`http://localhost:8000`** when the UI is on the host and the API is published on 8000).

This must be reachable from the **user’s machine**, not from inside the frontend container loopback.

### 3.10 Paths on disk (exports, documents, config)

Defaults are under `data/` (see **`app/config.py`** for field names):

- **`EXPORT_BASE_PATH`** — Transcript / export JSON layout (see architecture doc §11.3).
- Document and rules paths exist for uploads and library flows; Compose mounts **`./data/...`** into the API container.

Ensure directories exist or rely on compose/volume mounts as documented in **`docker-compose.yml`**.

---

## 4. Run everything with Docker Compose

From **`volta/`**:

```bash
cp .env.example .env
docker compose up --build
```

What this does:

1. Starts **PostgreSQL** with a healthcheck; the API waits for it.
2. Starts **Qdrant** and **placeholder** worker services so DNS names exist.
3. Builds and starts **`backend-api`** (FastAPI + Uvicorn on port 8000 inside the container, mapped to **`BACKEND_PORT`**).
4. After the API healthcheck passes, starts **`frontend`** (Next on 3000 inside the container, mapped to **`FRONTEND_PORT`**).

Verify:

- UI: **http://localhost:3000** (or your `FRONTEND_PORT`)
- API docs: **http://localhost:8000/docs**
- Health: **http://localhost:8000/api/v1/health**

Stop: `Ctrl+C` or `docker compose down`. Named volumes keep Postgres and Qdrant data unless you remove volumes explicitly.

---

## 5. Hybrid setup (recommended for active development)

Run **only** Postgres and Qdrant in Docker, run **API** and **UI** on the host for faster iteration.

### 5.1 Start databases

```bash
cd volta
docker compose up -d postgres qdrant
```

Wait until Postgres is healthy (`docker compose ps`).

### 5.2 Point `.env` at localhost services

Use a **`DATABASE_URL`** like:

`postgresql+asyncpg://volta:volta@127.0.0.1:5432/volta`

(use your real user/password/db from `.env`)

Use **`QDRANT_URL=http://127.0.0.1:6333`** (or the HTTP port you published).

Set **`NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000`** for the frontend dev server.

### 5.3 Backend (host)

```bash
cd volta
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Migrations run on startup when using PostgreSQL.

### 5.4 Frontend (host)

```bash
cd volta/frontend
npm install
NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000 npm run dev
```

Open **http://localhost:3000**.

---

## 6. Fully local API without Docker (limited)

You can run Uvicorn with only SQLite and no Qdrant by omitting URLs, but **most knowledge and persistence features expect PostgreSQL and Qdrant** as in the architecture. For a realistic dev environment, prefer **§4** or **§5**.

---

## 7. Tests

Install backend dependencies (same venv as above), then from **`volta/`**:

```bash
pytest
```

Run a single file:

```bash
pytest tests/test_health.py -q
```

`pyproject.toml` configures **`asyncio_mode = auto`** and test paths under **`tests/`**.

---

## 8. API discovery and useful endpoints

- **Swagger UI**: `GET /docs`
- **ReDoc**: `GET /redoc`
- **Health**: `GET /api/v1/health`
- **Config**: `GET /api/v1/config`, `PATCH /api/v1/config` (where allowed)
- **Metrics**: `GET /api/v1/metrics/summary`, `GET /api/v1/metrics/latency`

WebSocket entrypoints are documented in **`docs/architecture.md`**; the browser client derives the WS URL from **`NEXT_PUBLIC_API_BASE`**.

---

## 9. Troubleshooting

| Symptom | Things to check |
|--------|-------------------|
| Frontend cannot reach API | **`NEXT_PUBLIC_API_BASE`** must be a URL the **browser** can open; fix host/port and CORS **`CORS_ORIGINS`**. |
| CORS errors | Add your exact UI origin (scheme + host + port) to **`CORS_ORIGINS`**. |
| DB connection refused | Postgres not up, wrong **`DATABASE_URL`** host (`postgres` vs `127.0.0.1`), or wrong port. |
| Migrations / startup errors | Ensure **`DATABASE_URL`** uses **`+asyncpg`** for the app; Alembic converts internally for upgrade. |
| Qdrant errors | **`QDRANT_URL`** reachable from where the **API** runs (host vs container hostname). |
| `403` on sensitive routes | **`VOLTA_API_TOKEN`** / **`X-Volta-Actor`** requirements; see **§3.2**. |
| Port already in use | Change **`BACKEND_PORT`**, **`FRONTEND_PORT`**, or **`POSTGRES_PORT`** in `.env` and restart. |

---

## 10. Next steps

- Read **`docs/architecture.md`** for startup ordering, WS protocol, and worker contracts.
- Replace placeholder **`docker-compose.yml`** worker services with your real STT/TTS/LLM/embed/rerank images when ready.
- Keep **`.env`** out of version control and rotate any token you used in development before production.
