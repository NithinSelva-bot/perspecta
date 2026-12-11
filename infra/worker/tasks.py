"""RQ job entry points shared by api (enqueue) and worker (execute).

Step 3 version: `run_persona_job` only flips the persona/audit rows to
"running" so the queue wiring is proven end to end. Step 5 replaces the
body with the real call to P2's `run_persona()` plus result writing.
"""

import logging

from infra.app.db import SessionLocal
from infra.app.models import AuditRow, PersonaResultRow

logger = logging.getLogger(__name__)


def run_persona_job(audit_id: str, persona: str) -> dict[str, str]:
    with SessionLocal() as db:
        row = (
            db.query(PersonaResultRow)
            .filter_by(audit_id=audit_id, persona=persona)
            .one_or_none()
        )
        if row is None:
            logger.warning("run_persona_job: no persona_result row for %s/%s", audit_id, persona)
            return {"audit_id": audit_id, "persona": persona, "status": "missing_row"}
        row.status = "running"
        audit = db.get(AuditRow, audit_id)
        if audit is not None and audit.status == "queued":
            audit.status = "running"
        db.commit()
    logger.info("run_persona_job started audit=%s persona=%s", audit_id, persona)
    return {"audit_id": audit_id, "persona": persona, "status": "running"}
