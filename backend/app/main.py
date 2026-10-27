from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.db import Database
from app.core.errors import install_error_handlers
from app.modules.ai import service as ai_service
from app.modules.ai.providers import Provider
from app.modules.ai.router import router as ai_router
from app.modules.ai.worker import AIJobRunner
from app.modules.audit.router import router as audit_router
from app.modules.cases.router import router as cases_router
from app.modules.identity.router import router as identity_router
from app.modules.integrations.router import router as integrations_router
from app.modules.review.router import router as review_router
from app.modules.review.router import set_ai_outputs_provider
from app.modules.rules.router import router as rules_router

API_PREFIX = "/api/v1"


def create_app(
    settings: Settings | None = None, database: Database | None = None, ai_provider: Provider | None = None
) -> FastAPI:
    settings = settings or get_settings()
    db = database or Database(settings.database_url)
    runner = AIJobRunner(settings, db, ai_provider)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.auto_create_schema:
            db.create_all()
        if settings.seed_on_startup:
            from app.seed import seed_all

            with db.sessionmaker() as s:
                seed_all(s)
                s.commit()
        runner.resume_queued()
        yield
        runner.shutdown()

    app = FastAPI(title="LifeAnnx API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = db
    app.state.ai_runner = runner
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    set_ai_outputs_provider(ai_service.outputs_for_subject)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(identity_router)
    api.include_router(cases_router)
    api.include_router(rules_router)
    api.include_router(review_router)
    api.include_router(ai_router)
    api.include_router(integrations_router)
    api.include_router(audit_router)
    app.include_router(api)

    @app.get("/healthz", tags=["ops"])
    def healthz() -> dict:
        return {"status": "ok", "ai_provider": settings.ai_provider}

    return app
