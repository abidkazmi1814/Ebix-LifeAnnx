"""Annx — standalone annuity order-entry prototype within the LifeAnnx product family.

Runs as its own FastAPI app (port 8100, /api/annx/v1) against its own development database, reusing LifeAnnx core
modules read-only. Nothing in the LifeAnnx app (backend/app) depends on this package.
"""
