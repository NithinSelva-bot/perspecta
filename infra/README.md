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

## API (Step 3 — `infra/app/main.py`)

| Endpoint | Behaviour |
|---|---|
| `POST /api/audits` (201) | Validates `AuditRequest` (personas are the 3 contract literals, non-empty, no duplicates, http(s) URL). Creates the `audits` row + one `persona_results` row per persona, then enqueues **one RQ job per persona** on queue `perspecta` so personas run in parallel. Returns `{audit_id}`. `503` if Redis is unreachable (rows stay `queued`). |
| `GET /api/audits/{id}` | Assembles `AuditReport` from the rows (`404` if unknown). Status/score are derived from persona rows: `done` when all are terminal, else `running`/`queued`; score v1 = % of finished personas with `success`. |
| `GET /healthz` | Liveness, used by the compose healthcheck. |
| CORS | Origins from `CORS_ORIGINS` env (default `http://localhost:3000`). |

Models live in `infra/app/models.py`, engine/session in `infra/app/db.py`
(tables auto-created on startup — Alembic arrives in Step 4). The worker job
`infra.worker.tasks.run_persona_job` currently only marks rows `running`;
Step 5 expands it to call P2's `run_persona()` and write full results.

Smoke test (stack up):

```powershell
curl.exe -s -X POST http://127.0.0.1:8000/api/audits -H "Content-Type: application/json" `
  -d '{"url":"https://example.com","task":"add a product to cart","personas":["blind","low_vision","elderly_tamil"]}'
curl.exe -s http://127.0.0.1:8000/api/audits/<audit_id-from-above>
docker compose logs worker --tail 20
```
