from annx.config import AnnxSettings, assert_dev_database
from app.core.db import Database


def open_database(settings: AnnxSettings) -> Database:
    """The only way Annx opens a database: the dev/test guard runs first."""
    assert_dev_database(settings.database_url)
    return Database(settings.database_url)
