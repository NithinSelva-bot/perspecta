"""RQ job entry points shared by api (enqueue) and worker (execute).

Step 5: `run_persona_job` loads the audit, calls the persona engine, and
writes the full PersonaResult (steps/failure/video_url/duration/tokens/
cost) back to Postgres, then updates the audit status. The engine is
loaded through a seam: P2's `engine.runner.run_persona` when it exists,
otherwise the deterministic fake in infra.worker.fake_engine.
"""

import logging
import time

from infra.app.db import SessionLocal
from infra.app.models import AuditRow, PersonaResultRow

logger = logging.getLogger(__name__)
TERMINAL_STATUSES = {"success", "failed", "gave_up"}


def _load_run_persona():
    try:
        from engine.runner import run_persona

        return run_persona, "engine.runner.run_persona"
    except ImportError:
        from infra.worker.fake_engine import run_persona

        return run_persona, "infra.worker.fake_engine.run_persona (fake)"


def _refresh_audit_status(db, audit: AuditRow) -> None:
    rows = db.query(PersonaResultRow).filter_by(audit_id=audit.audit_id).all()
    if rows and all(r.status in TERMINAL_STATUSES for r in rows):
        audit.status = "done"
    elif any(r.status == "running" for r in rows):
        audit.status = "running"


def run_persona_job(audit_id: str, persona: str) -> dict:
    started = time.perf_counter()
    with SessionLocal() as db:
        audit = db.get(AuditRow, audit_id)
        row = (
            db.query(PersonaResultRow)
            .filter_by(audit_id=audit_id, persona=persona)
            .one_or_none()
        )
        if audit is None or row is None:
            logger.warning("run_persona_job: no audit/persona row for %s/%s", audit_id, persona)
            return {"audit_id": audit_id, "persona": persona, "status": "missing_row"}

        row.status = "running"
        audit.status = "running"
        db.commit()

        try:
            run_persona, source = _load_run_persona()
            logger.info("run_persona_job audit=%s persona=%s engine=%s", audit_id, persona, source)
            result = run_persona(
                persona=persona, url=audit.url, task=audit.task, audit_id=audit_id
            )
        except Exception as exc:
            elapsed = time.perf_counter() - started
            row.status = "failed"
            row.failure = {
                "step": len(row.steps or []),
                "reason": f"engine error: {exc.__class__.__name__}: {exc}",
                "element_html": "",
                "wcag_ref": "unknown",
                "fix_code": "",
            }
            row.duration_s = elapsed
            _refresh_audit_status(db, audit)
            db.commit()
            logger.exception("run_persona_job failed audit=%s persona=%s", audit_id, persona)
            raise

        row.status = result.status
        row.steps = [s.model_dump(mode="json") for s in result.steps]
        row.failure = result.failure.model_dump(mode="json") if result.failure else None
        row.video_url = result.video_url
        row.duration_s = result.duration_s or (time.perf_counter() - started)
        row.tokens = result.tokens
        row.cost_usd = result.cost_usd
        _refresh_audit_status(db, audit)
        db.commit()

        logger.info(
            "run_persona_job done audit=%s persona=%s status=%s duration_s=%.2f",
            audit_id, persona, result.status, row.duration_s,
        )
        return {
            "audit_id": audit_id,
            "persona": persona,
            "status": result.status,
            "duration_s": row.duration_s,
            "tokens": result.tokens,
            "cost_usd": result.cost_usd,
        }
