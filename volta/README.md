# Volta

Volta is a **real-time voice conversation platform**: a FastAPI backend, a Next.js web client, PostgreSQL for durable state, Qdrant for knowledge retrieval, and pluggable workers for speech, LLM, embeddings, and reranking. The authoritative product and system design live in the docs below.

## Documentation

| Document | Purpose |
|----------|---------|
| [docs/requirements.md](docs/requirements.md) | Product requirements, phases, and acceptance-style notes |
| [docs/architecture.md](docs/architecture.md) | System architecture, APIs, data flows, deployment ordering |
| [setup.md](setup.md) | **Environment setup** — local vs Docker, env vars, databases, tests, troubleshooting |

Start with **setup.md** if you are cloning the repo for the first time.

## What is in this repository

- **`app/`** — FastAPI application: REST API (`/api/v1/...`), WebSocket audio/session routes, orchestration, RAG/knowledge, rules, review, room mode, rate limits, CSRF-related headers for sensitive flows.
- **`frontend/`** — Next.js 14 UI: home, conversation, room, sessions, settings, knowledge upload/search.
- **`alembic/`** — Database migrations (applied automatically on API startup when using PostgreSQL).
- **`docker-compose.yml`** — Baseline stack: PostgreSQL, Qdrant, API, UI, and **placeholder** worker containers (Alpine `sleep` until you swap in real STT/TTS/LLM/embed/rerank images).
- **`.env.example`** — Annotated list of environment variables; copy to `.env` for local or Compose use.

## Quick start (full stack with Docker)

From this directory (`volta/`):

```bash
cp .env.example .env
docker compose up --build
```

Then open the UI at **http://localhost:3000** (default). The API defaults to **http://localhost:8000**. Interactive OpenAPI docs: **http://localhost:8000/docs**.

For step-by-step setup, hybrid local+Docker options, configuration details, and tests, see **[setup.md](setup.md)**.

## Health and configuration checks

- Aggregated health: `GET /api/v1/health`
- App configuration: `GET /api/v1/config` (and `PATCH` where allowed)
- Metrics: `GET /api/v1/metrics/summary`, `GET /api/v1/metrics/latency`

## Tests

```bash
cd volta
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

See **setup.md** for running a subset of tests and for prerequisites.

## Security note

Do not commit real secrets. Use `.env` locally (ignored by git). Optional `VOLTA_API_TOKEN` and actor headers protect sensitive routes; see **setup.md** and `.env.example`.
