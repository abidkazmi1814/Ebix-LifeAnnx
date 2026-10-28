# Annx — local setup and run

Annx is a standalone prototype: its own API (port **8100**) and web app (port **5273**) on its own development
database. It does not change or start the LifeAnnx app (ports 8000 / 5173 / 8080).

**Requirements:** Python 3.12 and Node 22+ (the repository's `backend/.venv` and Node 24 are used here). Docker is
only needed for the optional Postgres database.

## 1. Install dependencies (once)

Windows (PowerShell), from the repository root:

```bash
cd backend
.venv\Scripts\python.exe -m pip install -e ".[dev,annx]"
cd ..\annx-web
npm install
```

macOS/Linux: use `.venv/bin/python` instead of `.venv\Scripts\python.exe`.

If `backend/.venv` does not exist yet: `py -3.12 -m venv .venv` (Windows) or `python3.12 -m venv .venv`.

## 2. Configure (optional)

Defaults work without any file: SQLite development database `backend/annx_dev.db`. To change settings, copy the safe
example and edit it:

```bash
copy backend\annx\.env.example backend\.env.annx
```

| Variable | Default | Meaning |
|---|---|---|
| `ANNX_ENV` | `dev` | `dev` or `test` only — there is no production mode |
| `ANNX_DATABASE_URL` | `sqlite:///./annx_dev.db` | Must be an Annx development database: SQLite file named `annx_*.db`, or a local Postgres database `annx_dev` / `annx_test` |
| `ANNX_CORS_ORIGINS` | `["http://localhost:5273", …]` | Only needed if the web app is served from another origin |
| `ANNX_OUTBOX_DIR` | `./annx_outbox` | Simulated DTCC files are written to `<dir>/dtcc` (git-ignored); nothing is sent anywhere |
| `ANNX_AI_PROVIDER` | `offline` | `offline` (deterministic, no network), `off` (rule-based text only) or `anthropic` |
| `ANNX_ANTHROPIC_API_KEY` | empty | Only for `anthropic`; never put a key in a committed file |
| `ANNX_API_URL` (web) | `http://127.0.0.1:8100` | Where the Vite dev server forwards `/api/annx` |

Annx **refuses to start or migrate** against any other database (for example `lifeannx.db` or the LifeAnnx Postgres
database).

## 3. Create the database and load synthetic data

From `backend/`:

```bash
.venv\Scripts\python.exe -m annx db upgrade
.venv\Scripts\python.exe -m annx db seed
```

`upgrade` applies the reversible Alembic migrations; `seed` prints the synthetic users and their development keys.
Other commands: `db current`, `db downgrade [revision]` (default: empty database), `db reset` (downgrade, upgrade,
seed).

### Optional: Postgres instead of SQLite

With the repository's docker-compose Postgres running (`docker compose up -d db`), create the development database
once, then point Annx at it:

```bash
docker compose exec -T db psql -U lifeannx -d lifeannx -c "CREATE DATABASE annx_dev"
set ANNX_DATABASE_URL=postgresql+psycopg://lifeannx:lifeannx@localhost:5432/annx_dev
.venv\Scripts\python.exe -m annx db upgrade
.venv\Scripts\python.exe -m annx db seed
```

`annx_dev` is a separate development database next to LifeAnnx's; it is not a replacement for it.

## 4. Start the apps (two terminals)

API, from `backend/`:

```bash
.venv\Scripts\python.exe -m uvicorn annx.main:create_app --factory --host 127.0.0.1 --port 8100
```

Web app, from `annx-web/`:

```bash
npm run dev
```

| What | URL |
|---|---|
| Annx web app | http://localhost:5273 |
| Annx API | http://127.0.0.1:8100/api/annx/v1 |
| API docs | http://127.0.0.1:8100/docs (Authorize with a development key) |
| Health | http://127.0.0.1:8100/healthz |

Sign in by choosing a synthetic user, for example **Alex Rivera — Sales rep** (`annx_dev_rep`).

Stop each app with `Ctrl+C`.

## 4a. Sign-in accounts (Ebix LifeAnnx)

The sign-in page offers **email and password** and a separate **Sign in with SSO** button. The synthetic demo users
stay available under *Developer sign-in (synthetic users)* in development.

Give a person a sign-in account (the password is read from `ANNX_INITIAL_PASSWORD` or asked for without echo; it is
never a command-line argument, never printed, and stored only as a scrypt hash):

```bash
.venv\Scripts\python.exe -m annx auth provision --email name@ebix.com --name "Full Name" --partner SRS01 --home BOS --roles "Sales rep" --password --sso
```

Other commands: `auth reset-link --email …` (prints a one-time 24-hour reset link; development only),
`auth unlock --email …` (after 5 failed attempts the account locks for 15 minutes).

Sessions end after 20 idle minutes or 8 hours, at sign-out, or when the password changes. Passwords must have at least
8 characters with upper- and lower-case letters, a number and a special character, and differ from the last six.

**SSO** needs the corporate identity provider (OpenID Connect): set `ANNX_SSO_ISSUER`, `ANNX_SSO_CLIENT_ID`,
`ANNX_SSO_CLIENT_SECRET` (and optionally `ANNX_SSO_PROVIDER_NAME`) in `backend/.env.annx`, and register the redirect URI
`http://localhost:5273/api/annx/v1/auth/sso/callback` with the provider. Until then the SSO button is shown but
disabled with an explanation. Only accounts provisioned with `--sso` can sign in this way.

**Logo:** put the official file in `annx-web/public/brand/` as `ebix-logo.svg` (or `ebix-logo.png`). Without it the
sign-in page shows the product name only.

**Businesses (unified platform).** One sign-in can open two businesses: **life** (LifeAnnx, the existing
life-insurance case modules, served at `/api/v1`) and **annuity** (Annx, at `/api/annx/v1`). The server refuses every
API of a business the user has no access to. Accounts provisioned in Annx get annuity; give or take away access with:

```bash
.venv\Scripts\python.exe -m annx auth grant --email name@ebix.com --business life,annuity
```

(`--revoke` takes access away; `--tenant NAME` when the email exists in more than one organization.) The seed gives
the Annx demo users annuity only and the LifeAnnx demo users (`lax_dev_*` keys) life only, and loads the LifeAnnx life
sample cases into Summit Ridge Securities as well. `GET /api/annx/v1/platform/me` lists the signed-in user's
businesses.

In the web app (http://localhost:5273) a user with both businesses lands on **Select Your Business**
(`/admin/business-selection`); Life Insurance opens the LifeAnnx pages at `/admin/lifeannx`, Annuity opens Annx at
`/admin/annx`, and the switcher in the header moves between them without signing in again. A user with one business
goes straight to it. Try a life-only user with the developer key `lax_dev_summit_cm` (Developer sign-in → key).

Dashboards: `/admin/lifeannx` is the **Life Insurance dashboard** (life cases only; LifeAnnx's annuity cases are listed
apart as legacy), `/admin/annx` is the **Annuity dashboard** (Annx Home), and `/admin/executive-overview` is the
**Executive Overview** (headline counts per business, linked from the selection page and the header). Each figure
follows the visibility of its own business, so an advisor counts only their own cases.

## 5. Tests

```bash
cd backend
.venv\Scripts\python.exe -m pytest annx/tests        # Annx backend
.venv\Scripts\python.exe -m pytest                   # LifeAnnx backend (unchanged)
cd ..\annx-web
npm run typecheck
npm test
npm run build
```

Run the Annx backend tests on Postgres by setting `ANNX_TEST_DATABASE_URL` to a local `annx_test` database.

End-to-end test of the primary workflow (product choice → validation with AI explanation → documents → submission →
transmission). It starts its own throwaway API (port 8110, a temporary `annx_e2e_*.db`) and web server (port 5290), so
the running apps and `annx_dev.db` are not touched:

```bash
cd e2e
npx playwright test -c annx.config.ts
```

## 5a. A five-minute walkthrough

| Who (demo user) | Where | Try |
|---|---|---|
| Jamie Ortiz — carrier analyst | Products | Bank Edition is Scheduled and shows its blocking distributor profile |
| Taylor Brooks — product administrator | Shelf | Steady Rate 5 is off for Denver; Selection preview explains why |
| Casey Nguyen — compliance | Restrictions, Suitability | Effective rule for EAC-FIA-10; Try out scoring |
| Alex Rivera — sales rep | Status of Business | New application → wizard → Validate → Explain with AI → Submit |
| Morgan Chen — reviewer | Review queue | Open the case, ask for the documentation review, approve or decline |
| Quinn Harper — platform operator | Transmission | Run transmission; Simulate a reject |
| Drew Patel — auditor | Audit | Verify chain; Export period (CSV) |

## 6. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `SchemaNotReady: Annx database is at revision none` on API start | Migrations not applied: run `python -m annx db upgrade` |
| `UnsafeDatabaseError` | The database URL is not an Annx development database; use `annx_*.db` or Postgres `annx_dev` |
| `401 invalid or revoked API key` at sign-in | Seed not loaded in this database: run `python -m annx db seed`; LifeAnnx keys (`lax_dev_…`) do not work in Annx |
| `Port 5273 is in use` / `address already in use` for 8100 | Another process uses the port; stop it or change the port (`--port` for uvicorn, `server.port` in `annx-web/vite.config.ts`) |
| Web app shows "Loading…" forever or proxy errors | The API is not running on 8100, or `ANNX_API_URL` points elsewhere |
| Start from a clean database | `python -m annx db reset` (or delete `backend/annx_dev.db`, then upgrade and seed) |
