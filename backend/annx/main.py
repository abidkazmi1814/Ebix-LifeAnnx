"""Annx FastAPI application: `uvicorn annx.main:create_app --factory --port 8100`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from annx import migrate, observability
from annx.ai.gateway import build_provider
from annx.ai.router import router as ai_router
from annx.auditlog.router import router as audit_router
from annx.auth.router import router as auth_router
from annx.auth.service import SessionAuthProvider
from annx.config import AnnxSettings, describe_database, get_settings
from annx.db import open_database
from annx.organization.router import me_router as organization_me_router
from annx.organization.router import router as organization_router
from annx.platform.access import Business, require_business
from annx.platform.router import router as platform_router
from annx.products.router import router as products_router
from annx.review.router import router as review_router
from annx.shelf.router import router as shelf_router
from annx.suitability.router import router as suitability_router
from annx.transactions.router import router as transactions_router
from annx.transmission.router import router as transmission_router
from annx.validation.router import router as validation_router
from app.core.config import Settings as LifeAnnxSettings
from app.core.db import Database
from app.core.errors import install_error_handlers
from app.modules.ai import service as lifeannx_ai_service
from app.modules.ai.router import router as lifeannx_ai_router
from app.modules.ai.worker import AIJobRunner
from app.modules.audit.router import router as lifeannx_audit_router
from app.modules.cases.router import router as lifeannx_cases_router
from app.modules.identity.router import router as lifeannx_identity_router
from app.modules.integrations.router import router as lifeannx_integrations_router
from app.modules.review.router import router as lifeannx_review_router
from app.modules.review.router import set_ai_outputs_provider
from app.modules.rules.router import router as lifeannx_rules_router

API_PREFIX = "/api/annx/v1"
LIFEANNX_PREFIX = "/api/v1"  # the existing LifeAnnx life-insurance API, served unchanged (plan U1)
log = logging.getLogger("annx")


class SchemaNotReady(RuntimeError):
    pass


def lifeannx_settings(settings: AnnxSettings) -> LifeAnnxSettings:
    """LifeAnnx's own settings for its modules in the unified app: same database, schema owned by Annx migrations."""
    return LifeAnnxSettings(env=settings.env, database_url=settings.database_url, auto_create_schema=False,
                            ai_provider=settings.ai_provider, anthropic_api_key=settings.anthropic_api_key or None,
                            anthropic_model=settings.anthropic_model, ai_jobs_inline=settings.env == "test")


def create_app(settings: AnnxSettings | None = None, database: Database | None = None) -> FastAPI:
    settings = settings or get_settings()
    db = database or open_database(settings)
    runner = AIJobRunner(lifeannx_settings(settings), db)  # LifeAnnx AI jobs (life cases)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.check_schema_on_startup:
            current, head = migrate.current_revision(settings.database_url), migrate.head_revision()
            if current != head:
                raise SchemaNotReady(
                    f"Annx database is at revision {current or 'none'}, expected {head}. "
                    "Run: python -m annx db upgrade"
                )
        log.info("Annx started on %s", describe_database(settings.database_url))
        runner.resume_queued()
        yield
        runner.shutdown()

    app = FastAPI(title="Annx API (LifeAnnx prototype)", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = db
    app.state.ai_provider = build_provider(settings)  # offline by default; never called at startup
    app.state.ai_runner = runner
    set_ai_outputs_provider(lifeannx_ai_service.outputs_for_subject)
    # Sign-in sessions and the development keys both go through LifeAnnx's own authentication hook.
    app.state.auth_provider = SessionAuthProvider(settings)
    app.state.http = httpx.Client(follow_redirects=False)  # SSO calls to the identity provider
    install_error_handlers(app)
    observability.install(app)  # correlation ID on every request and response; safe 500 bodies
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

    # Every Annx (annuity) API requires annuity access; sign-in and "who am I" stay open to any signed-in user.
    annuity = [Depends(require_business(Business.ANNUITY))]
    api = APIRouter(prefix=API_PREFIX)
    for business_router in (organization_router, products_router, shelf_router, suitability_router,
                            transactions_router, validation_router, review_router, transmission_router, ai_router,
                            audit_router):
        api.include_router(business_router, dependencies=annuity)
    api.include_router(organization_me_router)
    api.include_router(platform_router)
    api.include_router(auth_router)
    app.include_router(api)

    # The LifeAnnx life-insurance modules, unchanged, behind life access.
    life = [Depends(require_business(Business.LIFE))]
    lifeannx = APIRouter(prefix=LIFEANNX_PREFIX)
    for business_router in (lifeannx_identity_router, lifeannx_cases_router, lifeannx_rules_router,
                            lifeannx_review_router, lifeannx_ai_router, lifeannx_integrations_router,
                            lifeannx_audit_router):
        lifeannx.include_router(business_router, dependencies=life)
    app.include_router(lifeannx)

    @app.get("/healthz", tags=["ops"])
    def healthz() -> dict:
        return {
            "status": "ok",
            "app": "annx",
            "env": settings.env,
            "database": describe_database(settings.database_url),
            "schema_revision": migrate.current_revision(settings.database_url),
        }

    return app
