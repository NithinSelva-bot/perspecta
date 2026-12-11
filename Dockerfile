# Perspecta infra image — shared by `api` and `worker` (compose overrides `command` for worker).
# Build context is the repo root so infra/ can import shared/, agents/ and engine/.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY infra/requirements.txt /app/infra/requirements.txt
RUN pip install --no-cache-dir -r /app/infra/requirements.txt

COPY infra /app/infra
COPY shared /app/shared
COPY agents /app/agents
COPY engine /app/engine

EXPOSE 8000

# Migrations run on api startup (Step 4). The worker service overrides
# this command with the RQ worker in docker-compose.yml.
# Port comes from $PORT (Infriqa/ACA injects it; local compose default 8000).
CMD ["sh", "-c", "alembic -c infra/alembic.ini upgrade head && exec uvicorn infra.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
