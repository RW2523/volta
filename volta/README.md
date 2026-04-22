# Volta (Phase 1–2 scaffold)

Binding specifications live in `docs/requirements.md` and `docs/architecture.md`.

Phase 2 adds structured JSON logging, `GET/PATCH /api/v1/config` (PostgreSQL `app_config` table when `DATABASE_URL` is set, otherwise `APP_CONFIG_LOCAL_PATH` JSON file), `GET /api/v1/metrics/summary` and `GET /api/v1/metrics/latency`, and aggregated health with persistence / voice / knowledge / review path status.

## Prerequisites

- Python 3.11+
- Node.js 20+
- Docker with Compose v2 (optional, for the full stack)

## Local backend

```bash
cd volta
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Check: `GET http://127.0.0.1:8000/api/v1/health`, `GET http://127.0.0.1:8000/api/v1/config`

## Local frontend

```bash
cd volta/frontend
npm install
NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000 npm run dev
```

Open `http://localhost:3000` (home) or `http://localhost:3000/conversation` for the Phase 3 voice shell.

WebSocket URL is derived from `NEXT_PUBLIC_API_BASE` (same host, `ws:` / `wss:` scheme).

## Docker Compose (full baseline)

```bash
cd volta
cp .env.example .env
docker compose up --build
```

Same health URL on host port `BACKEND_PORT` (default 8000).
