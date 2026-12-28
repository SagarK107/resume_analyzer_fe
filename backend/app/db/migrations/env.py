from logging.config import fileConfig

from alembic import context

# Import every model module here so autogenerate can see its tables.
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import get_engine

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def run_migrations() -> None:
    with get_engine().connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline mode (--sql) is not supported; run against a database.")

run_migrations()
