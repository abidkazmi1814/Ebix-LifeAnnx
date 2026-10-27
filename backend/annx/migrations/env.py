"""Alembic environment for the Annx development database.

The URL always comes from the caller (annx.migrate), which has already applied the dev-database guard; it is checked
again here so running `alembic` by hand cannot reach a non-Annx database.
"""

from alembic import context

from annx.config import assert_dev_database
from app.core.db import make_engine

config = context.config
url = config.get_main_option("sqlalchemy.url")
if not url:
    raise RuntimeError("No database URL; run migrations through `python -m annx db ...`")
assert_dev_database(url)


def run_migrations_offline() -> None:
    context.configure(url=url, literal_binds=True, version_table="annx_alembic_version",
                      render_as_batch=url.startswith("sqlite"))
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, version_table="annx_alembic_version",
                          render_as_batch=url.startswith("sqlite"))
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
