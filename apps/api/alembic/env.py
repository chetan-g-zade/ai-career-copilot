"""
Alembic environment configuration.

Supports both:
  - `alembic upgrade head`  (offline/online, async)
  - `pytest` fixtures calling create_all_tables()

All models must be imported here (or in their respective modules which
are imported here) so that Base.metadata is populated before Alembic
introspects it for autogenerate.

Model imports are added per-phase:
  Phase 3: from app.domain.user.models import *       # noqa: F401
  Phase 4: from app.domain.resume.models import *     # noqa: F401
  Phase 5: from app.domain.job.models import *        # noqa: F401
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# ── Import application config and Base ───────────────────────────────────────
from app.infrastructure.config import settings
from app.infrastructure.database import Base  # noqa: F401

# ── Model imports (expand as phases are added) ────────────────────────────────
from app.domain.user.models import AuditLog, User  # noqa: F401  # Phase 3
from app.domain.resume.models import Resume  # noqa: F401  # Phase 4
from app.domain.job.models import Job  # noqa: F401  # Phase 5
from app.domain.match.models import JobMatch  # noqa: F401  # Phase 6
# from app.domain.job.models import Job          # Phase 5

# ── Alembic Config ────────────────────────────────────────────────────────────
config = context.config

# Override sqlalchemy.url with the value from our Settings
config.set_main_option("sqlalchemy.url", settings.database_url)

# Set up logging from alembic.ini [loggers] section
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadata for autogenerate
target_metadata = Base.metadata


# ── Offline mode ──────────────────────────────────────────────────────────────
def run_migrations_offline() -> None:
    """
    Run migrations without a live DB connection.
    Generates SQL scripts for manual review or CI.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# ── Online mode (async) ───────────────────────────────────────────────────────
def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations within a connection."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Entry point for online async migrations."""
    asyncio.run(run_async_migrations())


# ── Dispatch ──────────────────────────────────────────────────────────────────
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
