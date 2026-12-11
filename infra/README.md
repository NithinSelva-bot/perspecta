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
| `api` | http://localhost:8000 (`/healthz`, `/docs`) | FastAPI, root `Dockerfile` (`$PORT`, default 8000) |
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
`infra.worker.tasks.run_persona_job` calls the persona engine and writes
full results (Step 5, below).

Smoke test (stack up):

```powershell
curl.exe -s -X POST http://127.0.0.1:8000/api/audits -H "Content-Type: application/json" `
  -d '{"url":"https://example.com","task":"add a product to cart","personas":["blind","low_vision","elderly_tamil"]}'
curl.exe -s http://127.0.0.1:8000/api/audits/<audit_id-from-above>
docker compose logs worker --tail 20
```

## Schema & object storage (Step 4)

**Alembic** lives in `infra/migrations/` (`infra/alembic.ini`), URL from
`DATABASE_URL`, metadata from `infra/app/models.py`. The api container runs
`alembic upgrade head` before uvicorn (see `infra/Dockerfile`), so deploys
migrate themselves. `0001_initial` creates `audits` + `persona_results`
and is tolerant of tables pre-created by the Step 3 `create_all` safety net
(local dev only — future migrations use plain DDL). Useful commands:

```powershell
docker compose exec api alembic -c infra/alembic.ini current
docker compose exec api alembic -c infra/alembic.ini upgrade head
docker compose exec api alembic -c infra/alembic.ini downgrade base   # destroys tables!
```

**Object storage** — screenshots/videos are files in S3-compatible storage,
never blobs in Postgres; rows store URLs (`video_url`, `steps[].screenshot_url`).
`infra/app/storage.py` wraps boto3 (`upload_bytes`, `object_url`, key helpers
`audits/{audit_id}/{persona}/steps/step-{n}.png` and `.../video.webm`).
Locally that's the `minio` compose service on **http://localhost:9000**
(community `11notes/minio` image — upstream MinIO removed its public
registry images in Sept 2026; production uses Infriqa storage instead)
(console :9001, bucket `perspecta-artifacts`, auto-created on first use);
inside containers the endpoint is `http://minio:9000` while
`S3_PUBLIC_BASE_URL` keeps browser-facing URLs on `localhost:9000`.
In production the same `S3_*` env vars point at Infriqa managed storage
(see Step 6) — no code change. Locally `S3_PUBLIC_READ=true` makes objects
publicly readable so the browser can render screenshot/video URLs directly;
set it `false` in production and `object_url()` falls back to presigned URLs
when `S3_PUBLIC_BASE_URL` is unset.

## Worker (Step 5 — `infra/worker/`)

`python -m infra.worker.main` runs an RQ worker on queue `perspecta`
(one job per persona, from Step 3). `tasks.run_persona_job(audit_id, persona)`
loads the audit row, calls the engine, and writes the returned
`PersonaResult` into `persona_results` (+ audit status → `done` when all
personas are terminal). Engine failures are recorded as a `failed` result
with the exception in `failure.reason` and re-raised so RQ's failed-job
registry/alerting sees them too.

**Engine interface expected from P2 (`/engine`):**

```python
from engine.runner import run_persona
result = run_persona(persona: str, url: str, task: str, audit_id: str) -> PersonaResult
```

Seam: `tasks._load_run_persona()` imports `engine.runner.run_persona` if it
exists, else falls back to `infra/worker/fake_engine.run_persona` — a
deterministic mock (sleeps `FAKE_RUN_SLEEP_S`, default 2s; uploads
placeholder screenshots/video to storage; blind→`success`,
low_vision→`failed` with a contrast failure, elderly_tamil→`gave_up`).
Integration day: P2 ships `engine/runner.py` with that signature and the
fake drops out with no worker changes. Job timeout is 600s, result TTL 24h
(set at enqueue in `infra/app/main.py`).
