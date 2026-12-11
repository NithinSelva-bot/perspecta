"""Database engine/session wiring (Step 3).

`init_db()` creates tables if missing (checkfirst) so local dev works
before Alembic lands in Step 4; Alembic's first migration uses the same
`Base.metadata.create_all`, so the two coexist without conflicts.
"""

import os
import time

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from infra.app.models import Base

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://perspecta:perspecta_local_dev_only@postgres:5432/perspecta",
)


def _engine_kwargs(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {"pool_pre_ping": True}


engine = create_engine(DATABASE_URL, **_engine_kwargs(DATABASE_URL))
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(retries: int = 10, delay_s: float = 1.0) -> None:
    """Create tables if missing, retrying while Postgres finishes booting."""
    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(engine)
            return
        except OperationalError:
            if attempt == retries:
                raise
            time.sleep(delay_s)
