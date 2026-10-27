"""Runs AI jobs off the request thread.

MVP: an in-process thread pool backed by the ai_jobs table. Jobs left `queued` by a restart are
picked up on startup. A production deployment would move this to a separate worker process/queue.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.core.config import Settings
from app.core.db import Database
from app.modules.ai import service
from app.modules.ai.models import AIJob
from app.modules.ai.providers import Provider, ProviderError, build_provider

log = logging.getLogger("lifeannx.ai")


class _UnavailableProvider:
    """Used when the configured provider cannot start (e.g. missing API key): every job falls back."""

    name = "anthropic"
    model = "unavailable"

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def complete(self, *args: object, **kwargs: object):  # noqa: ANN201
        raise ProviderError(self.reason)


class AIJobRunner:
    def __init__(self, settings: Settings, database: Database, provider: Provider | None = None) -> None:
        self.settings = settings
        self.database = database
        if provider is None:
            try:
                provider = build_provider(settings)
            except ProviderError as exc:
                log.warning("AI provider unavailable, using rule-based fallback: %s", exc)
                provider = _UnavailableProvider(str(exc))
        self.provider = provider
        self._pool = None if settings.ai_jobs_inline else ThreadPoolExecutor(max_workers=2, thread_name_prefix="ai")

    def submit(self, job_id: str, tenant_id: str) -> None:
        if self._pool is None:
            self._run(job_id, tenant_id)
        else:
            self._pool.submit(self._run, job_id, tenant_id)

    def _run(self, job_id: str, tenant_id: str) -> None:
        with self.database.sessionmaker() as db:
            try:
                service.execute_job(db, job_id, tenant_id, self.provider)
            except Exception:  # noqa: BLE001
                log.exception("AI job %s crashed", job_id)

    def resume_queued(self) -> None:
        with self.database.sessionmaker() as db:
            pending = db.execute(select(AIJob.id, AIJob.tenant_id).where(AIJob.status.in_(["queued", "running"])))
            rows = list(pending)
            for job_id, _ in rows:
                job = db.get(AIJob, job_id)
                if job is not None:
                    job.status = "queued"
            db.commit()
        for job_id, tenant_id in rows:
            self.submit(job_id, tenant_id)

    def shutdown(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)
