# /infra — P3 (API, queue, deploy, ops)

Owned by P3. FastAPI (`POST /api/audits`, `GET /api/audits/{id}`, `/healthz`),
Redis + RQ worker (one job per persona), Postgres, object storage,
Docker Compose locally, Infriqa deployment + observability in production.

Branch: `p3-infra`. PR into `main` only — never push directly to `main`.
Built step by step: repo skeleton → compose → API → DB/storage → worker → Infriqa deploy → ops.
