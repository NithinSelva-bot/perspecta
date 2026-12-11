"""Perspecta API (Step 3).

POST /api/audits        validate AuditRequest, create audit + one
                        persona_results row per persona, enqueue one RQ
                        job per persona (parallel) on queue "perspecta".
GET  /api/audits/{id}   assemble AuditReport from the rows.
GET  /healthz           liveness (used by the compose healthcheck).
CORS                    origins from CORS_ORIGINS env (comma-separated).

Score v1: percentage of *finished* personas with status "success"
(0 while none have finished). Axe penalties join in later steps.
"""

import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import timezone
from urllib.parse import urlparse

import redis
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from redis.exceptions import RedisError
from rq import Queue
from sqlalchemy.orm import Session

from infra.app import storage
from infra.app.db import get_db, init_db
from infra.app.models import AuditRow, PersonaResultRow

logger = logging.getLogger(__name__)
from shared.contracts import AuditReport, AuditRequest, PersonaResult

QUEUE_NAME = "perspecta"
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
TERMINAL_STATUSES = {"success", "failed", "gave_up"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Best effort (Step 4): a missing/unreachable bucket must not stop the
    # API booting; uploads re-check via storage.ensure_bucket() anyway.
    try:
        storage.ensure_bucket()
    except Exception:  # noqa: BLE001 - logged, startup continues
        logger.warning("object storage bucket check failed at startup", exc_info=True)
    yield


app = FastAPI(title="Perspecta API", version="0.2.0", lifespan=lifespan)

_cors_origins = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    allow_credentials=False,
)


def _queue() -> Queue:
    return Queue(QUEUE_NAME, connection=redis.Redis.from_url(REDIS_URL))


def _derive_status(rows: list[PersonaResultRow]) -> str:
    if rows and all(r.status in TERMINAL_STATUSES for r in rows):
        return "done"
    if any(r.status == "running" for r in rows):
        return "running"
    return "queued"


def _compute_score(rows: list[PersonaResultRow]) -> int:
    finished = [r for r in rows if r.status in TERMINAL_STATUSES]
    if not finished:
        return 0
    successes = sum(1 for r in finished if r.status == "success")
    return round(100 * successes / len(finished))


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "perspecta-api"}


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "perspecta-api", "docs": "/docs"}


@app.post("/api/audits", status_code=201)
def create_audit(payload: AuditRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    parsed = urlparse(payload.url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=422, detail="url must be an http(s) URL")
    if not payload.personas:
        raise HTTPException(status_code=422, detail="personas must not be empty")
    if len(set(payload.personas)) != len(payload.personas):
        raise HTTPException(status_code=422, detail="personas must not contain duplicates")

    audit_id = str(uuid.uuid4())
    db.add(
        AuditRow(
            audit_id=audit_id,
            url=payload.url,
            task=payload.task,
            status="queued",
            axe_violations=[],
        )
    )
    db.add_all(
        PersonaResultRow(audit_id=audit_id, persona=persona, status="running")
        for persona in payload.personas
    )
    db.commit()

    try:
        queue = _queue()
        for persona in payload.personas:
            queue.enqueue(
                "infra.worker.tasks.run_persona_job",
                audit_id,
                persona,
                job_timeout=600,
                result_ttl=86400,
            )
    except RedisError as exc:
        raise HTTPException(
            status_code=503, detail=f"queue unavailable (audit {audit_id} created as queued): {exc}"
        ) from exc

    return {"audit_id": audit_id}


@app.get("/api/audits/{audit_id}", response_model=AuditReport)
def get_audit(audit_id: str, db: Session = Depends(get_db)) -> AuditReport:
    audit = db.get(AuditRow, audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail="audit not found")

    rows = list(audit.results)
    created_at = audit.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return AuditReport(
        audit_id=audit.audit_id,
        url=audit.url,
        task=audit.task,
        created_at=created_at,
        status=_derive_status(rows),
        results=[
            PersonaResult(
                audit_id=row.audit_id,
                persona=row.persona,
                status=row.status,
                steps=row.steps or [],
                failure=row.failure,
                video_url=row.video_url,
                duration_s=row.duration_s,
                tokens=row.tokens,
                cost_usd=row.cost_usd,
            )
            for row in rows
        ],
        axe_violations=audit.axe_violations or [],
        score=_compute_score(rows),
    )
