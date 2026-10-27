# LifeAnnx developer commands. On Windows run from Git Bash (or use the raw commands in README.md).
ifeq ($(OS),Windows_NT)
  VENV_BIN := backend/.venv/Scripts
  PYTHON_BOOT ?= py -3.12
else
  VENV_BIN := backend/.venv/bin
  PYTHON_BOOT ?= python3.12
endif
PY := $(abspath $(VENV_BIN))/python
PG_TEST_URL ?= postgresql+psycopg://lifeannx:lifeannx@localhost:5432/lifeannx_test

.PHONY: help install seed api web dev test test-backend test-backend-pg test-frontend lint typecheck build e2e up down clean

help:            ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-17s %s\n", $$1, $$2}'

install:         ## Create the venv and install backend, frontend and e2e dependencies
	cd backend && $(PYTHON_BOOT) -m venv .venv && $(PY) -m pip install -e ".[dev]"
	cd frontend && npm install
	cd e2e && npm install && npx playwright install chromium

seed:            ## Create tables and load fictional seed data into the configured database
	cd backend && $(PY) -m app.seed

api:             ## Run the API on :8000 (SQLite by default)
	cd backend && $(PY) -m uvicorn app.main:create_app --factory --reload --port 8000

web:             ## Run the web app on :5173 (proxies /api to :8000)
	cd frontend && npm run dev

test: test-backend test-frontend  ## Backend (SQLite) and frontend tests

test-backend:    ## Backend tests on in-memory SQLite
	cd backend && $(PY) -m pytest

test-backend-pg: ## Backend tests on Postgres (needs a server at PG_TEST_URL, e.g. `docker compose up -d db`)
	cd backend && LIFEANNX_TEST_DATABASE_URL=$(PG_TEST_URL) $(PY) -m pytest

test-frontend:   ## Vitest
	cd frontend && npm test

lint:            ## Ruff + TypeScript typecheck
	cd backend && $(PY) -m ruff check .
	cd frontend && npm run typecheck

typecheck:       ## TypeScript typecheck only
	cd frontend && npm run typecheck

build:           ## Production frontend build
	cd frontend && npm run build

e2e:             ## Playwright smoke test (starts its own API and web servers)
	cd e2e && npx playwright test

up:              ## docker compose: Postgres + API + web on http://localhost:8080
	docker compose up --build

down:            ## Stop the compose stack (keeps the database volume)
	docker compose down

clean:           ## Remove build output and caches
	rm -rf frontend/dist e2e/test-results e2e/playwright-report backend/.pytest_cache backend/.ruff_cache
