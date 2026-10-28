"""Annx command line.

    python -m annx db upgrade [revision]     apply migrations (default: head)
    python -m annx db downgrade [revision]   reverse migrations (default: base = empty database)
    python -m annx db current                show the applied revision
    python -m annx db seed                   load synthetic seed data (idempotent)
    python -m annx db reset                  downgrade to base, upgrade to head, seed
    python -m annx auth provision|reset-link|unlock …   sign-in accounts (see `python -m annx auth -h`)

Every command refuses databases that are not Annx development/test databases.
"""

import sys

from annx import migrate
from annx.config import describe_database, get_settings
from annx.db import open_database
from annx.seed import PARTNERS, seed_all

USAGE = __doc__


def _seed(url: str) -> None:
    database = open_database(get_settings())
    with database.sessionmaker() as db:
        result = seed_all(db)
        db.commit()
    database.engine.dispose()
    print("Seed:", "created" if result.created else "already present (no changes)")
    print("Development API keys (synthetic users):")
    for partner in PARTNERS:
        for u in partner.users:
            print(f"  {partner.partner_code}  {u.persona:<44} {u.name:<14} {u.key}")


def main(argv: list[str]) -> int:
    if argv[:1] == ["auth"]:
        from annx.auth.cli import main as auth_main

        return auth_main(argv[1:])
    if len(argv) < 2 or argv[0] != "db":
        print(USAGE)
        return 2
    settings = get_settings()
    url = settings.database_url
    action, arg = argv[1], (argv[2] if len(argv) > 2 else None)
    print(f"Annx database: {describe_database(url)} (env={settings.env})")
    if action == "upgrade":
        migrate.upgrade(url, arg or "head")
    elif action == "downgrade":
        migrate.downgrade(url, arg or "base")
    elif action == "current":
        print("Current revision:", migrate.current_revision(url) or "none", "| head:", migrate.head_revision())
    elif action == "seed":
        _seed(url)
    elif action == "reset":
        migrate.downgrade(url, "base")
        migrate.upgrade(url, "head")
        _seed(url)
    else:
        print(USAGE)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
