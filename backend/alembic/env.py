from __future__ import annotations

import os

from alembic import context
from config import get_settings
from models.database import Base

config = context.config
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = os.getenv("ALEMBIC_DATABASE_URL") or get_settings().database_url
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    from sqlalchemy import create_engine
    url = os.getenv("ALEMBIC_DATABASE_URL") or get_settings().database_url
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
