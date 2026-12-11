# /infra — P3 (API, queue, deploy, ops)

Owned by P3. FastAPI (`POST /api/audits`, `GET /api/audits/{id}`, `/healthz`),
Redis + RQ worker (one job per persona), Postgres, object storage,
Docker Compose locally, Infriqa deployment + observability in production.

Branch: `p3-infra`. PR into `main` only — never push directly to `main`.
Built step by step: repo skeleton → compose → API → DB/storage → worker → Infriqa deploy → ops.

## Local dev (Step 2 — `../docker-compose.yml`)

```powershell
docker compose up --build
```

| Service | URL / port | Notes |
|---|---|---|
| `api` | http://localhost:8000 (`/healthz`, `/docs`) | FastAPI, `infra/Dockerfile` |
| `worker` | — | Bare RQ worker on queue `perspecta` until Step 5 |
| `redis` | localhost:6379 | Queue broker, AOF persistence |
| `postgres` | localhost:5433 (host) → 5432 (container) | Data in named volume `pgdata`; host port 5433 avoids clashing with a host PostgreSQL on 5432 |
| `web` | http://localhost:3000 | Static skeleton until P4's Next.js app lands |

Stop with `docker compose down`; wipe data with `docker compose down -v`.
