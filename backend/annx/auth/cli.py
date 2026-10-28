"""`python -m annx auth ...` - the admin process for sign-in accounts (development and QA).

    provision --email E --name N [--partner SRS01] [--home BOS] [--roles "Role A,Role B"] [--persona P]
              [--password] [--sso]
        Creates the user if needed (in the partner's organization, roles across all business units) and enables the
        chosen sign-in methods. With --password the password is read from the ANNX_INITIAL_PASSWORD environment
        variable, or asked for without echo; it is never a command-line argument, never printed, and stored only as
        a hash.
    reset-link --email E   creates a one-time password reset link (24 hours) and prints it (dev/test only)
    unlock --email E       clears a lockout after failed attempts
    grant --email E --business life,annuity [--revoke]
        Gives (or with --revoke takes away) access to the businesses of the unified platform: life (LifeAnnx) and
        annuity (Annx). Add --tenant NAME when the email exists in more than one organization.
"""

import argparse
import getpass
import os

from sqlalchemy import select

from annx.auth import service
from annx.auth.models import UserAuth
from annx.config import get_settings
from annx.db import open_database
from annx.organization import service as org
from annx.organization.models import BusinessUnit, PartnerProfile, Role, UserProfile, UserRole
from annx.platform import access
from annx.platform.access import Business
from app.core.errors import DomainError
from app.modules.identity import service as identity
from app.modules.identity.models import Tenant, User
from app.modules.identity.permissions import Role as LifeAnnxRole

PASSWORD_ENV = "ANNX_INITIAL_PASSWORD"


def _password() -> str:
    value = os.environ.get(PASSWORD_ENV)
    if value:
        return value
    first = getpass.getpass("New password (not shown): ")
    if first != getpass.getpass("Repeat the password: "):
        raise SystemExit("The passwords do not match.")
    return first


def provision(args: argparse.Namespace) -> None:
    settings = get_settings()
    database = open_database(settings)
    with database.sessionmaker() as db:
        partner = db.scalar(select(PartnerProfile).where(PartnerProfile.partner_code == args.partner))
        if partner is None:
            raise SystemExit(f"No partner with code {args.partner}. Run `python -m annx db seed` first.")
        tid = partner.tenant_id
        email = args.email.strip().lower()
        user = db.scalar(select(User).where(User.tenant_id == tid, User.email == email))
        created = user is None
        if created:
            user = identity.create_user(db, tid, email, args.name, LifeAnnxRole.ADMIN)
            access.grant(db, tid, user.id, Business.ANNUITY)  # provisioned into an Annx partner
        units = {u.code: u for u in db.scalars(select(BusinessUnit).where(BusinessUnit.tenant_id == tid))}
        home = units.get(args.home) if args.home else None
        if args.home and home is None:
            raise SystemExit(f"No business unit {args.home} in {args.partner}.")
        if db.scalar(select(UserProfile).where(UserProfile.user_id == user.id)) is None:
            org.set_profile(db, tid, user.id, args.persona, home.id if home else None)
        roles = {r.name: r for r in db.scalars(select(Role).where(Role.tenant_id == tid))}
        for name in [n.strip() for n in args.roles.split(",") if n.strip()]:
            if name not in roles:
                raise SystemExit(f"No role {name!r} in {args.partner}; roles: {', '.join(sorted(roles))}")
            if db.scalar(select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == roles[name].id,
                                                UserRole.business_unit_id.is_(None))) is None:
                db.add(UserRole(tenant_id=tid, user_id=user.id, role_id=roles[name].id, business_unit_id=None))
        db.flush()
        try:
            service.provision(db, user, password=_password() if args.password else None,
                              password_enabled=args.password, sso_enabled=args.sso)
        except DomainError as exc:
            raise SystemExit(f"Not provisioned: {exc}") from None
        db.commit()
        methods = [m for m, on in (("password", args.password), ("SSO", args.sso)) if on]
        print(f"{'Created' if created else 'Updated'} {email} in {args.partner}; sign-in: {', '.join(methods)}.")
    database.engine.dispose()


def reset_link(args: argparse.Namespace) -> None:
    settings = get_settings()
    database = open_database(settings)
    with database.sessionmaker() as db:
        service.request_reset(db, settings, args.email)
        db.commit()
        from annx.review.models import Notification

        auth = service.find(db, args.email)
        note = db.scalar(select(Notification).where(Notification.recipient_id == (auth.user_id if auth else ""),
                                                    Notification.kind == "password_reset")
                         .order_by(Notification.created_at.desc()).limit(1))
        print(note.body if note else "No password sign-in for that email.")
    database.engine.dispose()


def unlock(args: argparse.Namespace) -> None:
    database = open_database(get_settings())
    with database.sessionmaker() as db:
        auth = db.scalar(select(UserAuth).where(UserAuth.email == args.email.strip().lower()))
        if auth is None:
            raise SystemExit("No sign-in account for that email.")
        auth.failed_count, auth.locked_until = 0, None
        db.commit()
        print("Unlocked.")
    database.engine.dispose()


def grant(args: argparse.Namespace) -> None:
    wanted = [b.strip() for b in args.business.split(",") if b.strip()]
    unknown = [b for b in wanted if b not in [x.value for x in Business]]
    if not wanted or unknown:
        raise SystemExit(f"Unknown business {', '.join(unknown) or '(none)'}; choose from: life, annuity.")
    database = open_database(get_settings())
    with database.sessionmaker() as db:
        query = select(User).join(Tenant, Tenant.id == User.tenant_id).where(User.email == args.email.strip().lower())
        if args.tenant:
            query = query.where(Tenant.name == args.tenant)
        users = list(db.scalars(query))
        if not users:
            raise SystemExit("No user with that email.")
        if len(users) > 1:
            names = ", ".join(sorted(db.get(Tenant, u.tenant_id).name for u in users))
            raise SystemExit(f"That email exists in several organizations ({names}); add --tenant NAME.")
        user = users[0]
        for business in wanted:
            if args.revoke:
                access.revoke(db, user.tenant_id, user.id, business)
            else:
                access.grant(db, user.tenant_id, user.id, business)
        db.commit()
        print(f"{user.email} can open: {', '.join(access.businesses_of(db, user.id)) or 'no business'}.")
    database.engine.dispose()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m annx auth", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("provision")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--partner", default="SRS01")
    p.add_argument("--home", default=None, help="business unit code of the home unit, e.g. BOS")
    p.add_argument("--persona", default="")
    p.add_argument("--roles", default="")
    p.add_argument("--password", action="store_true")
    p.add_argument("--sso", action="store_true")
    p.set_defaults(func=provision)
    r = sub.add_parser("reset-link")
    r.add_argument("--email", required=True)
    r.set_defaults(func=reset_link)
    u = sub.add_parser("unlock")
    u.add_argument("--email", required=True)
    u.set_defaults(func=unlock)
    g = sub.add_parser("grant")
    g.add_argument("--email", required=True)
    g.add_argument("--business", required=True, help="life, annuity or both: life,annuity")
    g.add_argument("--tenant", default=None, help="organization name, when the email is in more than one")
    g.add_argument("--revoke", action="store_true")
    g.set_defaults(func=grant)
    args = parser.parse_args(argv)
    if args.cmd == "provision" and not (args.password or args.sso):
        parser.error("choose --password, --sso or both")
    args.func(args)
    return 0
