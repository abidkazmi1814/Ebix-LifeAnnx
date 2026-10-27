"""Annx FastAPI application: `uvicorn annx.main:create_app --factory --port 8100`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from annx import migrate
from annx.ai.gateway import build_provider
from annx.ai.router import router as ai_router
from annx.auditlog.router import router as audit_router
from annx.config import AnnxSettings, describe_database, get_settings
from annx.db import open_database
from annx.organization.router import router as organization_router
from annx.products.router import router as products_router
from annx.review.router import router as review_router
from annx.shelf.router import router as shelf_router
from annx.suitability.router import router as suitability_router
from annx.transactions.router import router as transactions_router
from annx.transmission.router import router as transmission_router
from annx.validation.router import router as validation_router
from app.core.db import Database
from app.core.errors import install_error_handlers

API_PREFIX = "/api/annx/v1"
log = logging.getLogger("annx")


class SchemaNotReady(RuntimeError):
    pass


def create_app(settings: AnnxSettings | None = None, database: Database | None = None) -> FastAPI:
    settings = settings or get_settings()
    db = database or open_database(settings)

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
        yield

    app = FastAPI(title="Annx API (LifeAnnx prototype)", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = db
    app.state.ai_provider = build_provider(settings)  # offline by default; never called at startup
    install_error_handlers(app)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(organization_router)
    api.include_router(products_router)
    api.include_router(shelf_router)
    api.include_router(suitability_router)
    api.include_router(transactions_router)
    api.include_router(validation_router)
    api.include_router(review_router)
    api.include_router(transmission_router)
    api.include_router(ai_router)
    api.include_router(audit_router)
    app.include_router(api)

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
