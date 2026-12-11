"""Alembic environment (Step 4).

- URL comes from DATABASE_URL env (inside containers: compose service host).
- script_location is pinned to this directory so `alembic -c infra/alembic.ini`
  works from the repo root.
- target_metadata is the SQLAlchemy Base, so `alembic revision --autogenerate`
  sees infra/app/models.py.
"""

import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

from infra.app.models import Base

config = context.config

migrations_dir = str(Path(__file__).resolve().parent)
config.set_main_option("script_location", migrations_dir)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

database_url = os.environ.get("DATABASE_URL")
if database_url:
    # configparser treats % as interpolation syntax; escape it.
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
