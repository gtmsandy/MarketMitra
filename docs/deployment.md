# Native deployment runbook

This runbook prepares MarketMitra for a future approved public deployment
without Docker. It does not create cloud resources, publish data, or change a
database. The reviewed release baseline is `c0038156fd131ed32dc46377721564e988844c06`;
the Alembic head is `0010`.

## Recommended topology

Use a static React site, one native FastAPI process, and one managed PostgreSQL
database:

```text
Browser --HTTPS--> static frontend (Vite build)
   | credentialed HTTPS/CORS requests
   +-------------> native Uvicorn/FastAPI API --TLS--> managed PostgreSQL
```

The repository's current application is already split this way. `frontend/dist`
is a static artifact and the API is started from `backend` with one worker. The
existing `Dockerfile` is retained only for compatibility with an explicitly
approved future container deployment;
it is not required by this runbook or the CI deployment-artifact job.

### Protected cloud database initialization

When a local network cannot reach the approved Supabase pooler, use the
manual-only GitHub Actions workflow
`.github/workflows/initialize-deployment.yml`. It runs only from `main`,
requires the reviewed commit SHA as an input, uses the protected
`deployment-init` environment, and defaults to a read-only dry run. The
initializer itself remains the only migration and fixture write path.

Create the environment at
`https://github.com/gtmsandy/MarketMitra/settings/environments/new` with that
exact name and require an approving reviewer before an `apply` run. Add only
these environment secrets:

- `MARKETMITRA_SUPABASE_DATABASE_URL`: the approved Supabase session-pooler
  URI for database `postgres`, using the `postgres.<project-ref>` role and
  `sslmode=verify-full` (never commit or paste the password into a workflow).
- `MARKETMITRA_SUPABASE_CA_CERT`: the Supabase CA certificate PEM downloaded
  from the project dashboard.

The project reference is pinned in the workflow to
`ovvhmswferqyicjhbfma`; no other Supabase project is accepted. To run it, open
Actions → Initialize deployment database → Run workflow, select `dry-run`,
enter the exact reviewed `main` SHA, and start the run. Only after the dry run
and its database identity output are reviewed should an environment reviewer
authorize a separate `apply` run with the same SHA. The workflow writes the CA
certificate only under the runner's temporary directory and removes it in an
always-run cleanup step.

### Supabase runtime access boundary (applied)

The approved Supabase security migration `marketmitra_runtime_access_boundary`
has been applied to the `marketmitra` project. It is an operational database
change, not an Alembic revision, and must not be re-run by application startup
or deployment initialization.

Verified boundary:

- Row-level security is enabled on all 13 application tables.
- Direct table grants to `anon`, `authenticated`, and `service_role` are
  revoked.
- The `marketmitra_runtime` role is the dedicated runtime login role. It remains
  a non-superuser with `NOCREATEDB`, `NOCREATEROLE`, no replication privileges,
  and `NOBYPASSRLS`; application code must not grant it broader access or use
  it to bypass the boundary. Its credential is managed only in the platform
  secret store.
- Existing Alembic revision `0010` and application data are preserved.
- Runtime connections must use the approved Supabase session pooler with
  certificate verification (`sslmode=verify-full`) and a separately managed
  least-privilege login credential. Never commit the credential, connection
  URI, or CA certificate.

After changing a platform secret, verify database identity, migration revision,
and expected counts through the protected deployment workflow before declaring
the service ready. If authentication fails, do not weaken TLS, grant public
table access, or re-run initialization.

## Provider choices (verified 2026-12-12)

| Option | Native placement | Cost/limits | Suitability |
| --- | --- | --- | --- |
| Zero-cost demo | Render static site + Render free web service + Supabase free Postgres | Render free web sleeps after 15 minutes; Render free Postgres expires after 30 days; Supabase free projects pause after inactivity and have no automatic backups | Temporary placement demonstration only |
| Recommended reliable demo | Render static site + Render paid web service + Render paid Postgres | About $7/month for the smallest paid web service plus about $6/month for the smallest paid Postgres tier, before taxes/usage; static sites are free | Persistent, explainable interview deployment |
| Future scale | Same topology with a larger API/database tier | Add capacity only after measured demand; introduce shared rate limiting/pooling then | Not needed now |

Official references: [Render free services](https://render.com/docs/free),
[Render pricing](https://render.com/pricing), [Render native Python hosting](https://render.com/hosting/python),
[Render static React hosting](https://render.com/hosting/react), [Render PostgreSQL](https://render.com/docs/postgresql),
[Supabase pricing](https://supabase.com/pricing), [Supabase database-only pricing](https://supabase.com/kb/faqs/platform/database-only-cost),
[Railway pricing](https://railway.com/pricing), [Koyeb pricing](https://www.koyeb.com/docs/faqs/pricing),
[Vercel Hobby](https://vercel.com/docs/plans/hobby), and [Cloudflare Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/).

The recommended option is the lowest-cost option that avoids free-tier expiry,
sleeping API instances, and an undurable database. No provider account,
payment method, domain, or resource is created as part of Stage 4.

## Native build and startup

Use Python 3.14 (`backend/.python-version`) and Node 24 in the provider build
environment. Run each command from the stated directory:

```powershell
# backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --requirement requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port $env:PORT --workers 1 --no-proxy-headers

# frontend (build-time only)
cd ..\frontend
npm ci
$env:VITE_API_BASE_URL = 'https://<api-host>'
npm run build
```

The platform must provide `PORT`; do not use reload mode. Migrations and
synthetic-data initialization are separate, explicitly approved one-shot
operations, never application startup hooks. Serve `frontend/dist` with SPA
fallback to `index.html`.

### Unified native deployment

The unified Render service builds `frontend` and `backend` from the repository
root and starts FastAPI as the single public origin. Production builds omit
`VITE_API_BASE_URL`; the browser derives `/api/v1` and WebSocket URLs from its
own HTTPS origin. The backend serves only the verified `frontend/dist` output
and keeps `/api/v1` routes ahead of the SPA fallback.

Database initialization is a separate, operator-run command and is dry-run by
default. It requires the exact approved Supabase project reference, a TLS
connection to database `postgres`, and an explicit authorization environment
variable. It reuses Alembic, provenance validation, and the existing ingestion
services; it never runs as an API request or ordinary startup hook. Credentials
must come from the platform secret store or a protected local environment, not
from source files or frontend variables.

GitHub Actions uses the runner's native PostgreSQL installation for both
database integration and authenticated browser jobs. The jobs create only the
ephemeral `marketmitra_ci` role/database, configure localhost access, and run
the existing migration, fixture, and browser checks; no PostgreSQL service
container is required.

## Environment contract

Backend names are defined by `backend/app/core/config.py` and
`deploy/production.env.example`: `APP_ENV=production`,
`MARKET_DATA_SOURCE=postgres`, `DATABASE_URL` (remote PostgreSQL with
`sslmode=verify-full` where supported), `CORS_ORIGINS`, `TRUSTED_HOSTS`,
`HTTPS_DEPLOYMENT`, `HSTS_ENABLED`, the `HTTP_RATE_LIMIT_*` settings,
`WEBSOCKET_MAX_CONNECTIONS`, and the `DB_*` pool/timeout settings.
Keep `LIVE_MARKET_ENABLED=false` and use the approved synthetic fixture unless
provider authorization and publication rights are separately documented.
`VITE_API_BASE_URL` is public build configuration, never a secret. Inject the
database credential and any provider credential through the platform secret
store; never use frontend variables, image layers, or build arguments for them.
Production configuration fails closed unless PostgreSQL, explicit HTTPS CORS,
trusted hosts, credentials, and encrypted database transport are present.

## Database, migration, and data policy

Provision a managed PostgreSQL database separately, run `alembic upgrade head`
from an approved release, and verify `/api/v1/health/ready` before smoke tests.
The schema supports PostgreSQL 17/18-compatible SQL and requires no extension
beyond the standard database features used by the migrations. The current
synthetic fixtures are small (six instruments and 744 extended historical price
rows in the rehearsal environment), so storage is not a limiting factor; growth
comes from future historical rows and portfolio/audit records.

Only the provenance-approved fictional fixtures may be published by default.
The repository does not establish redistribution rights for genuine NEPSE data;
do not publish or present restricted data as live market data. Keep synthetic,
historical, and live labels visible in the API and UI.

## Authentication and account policy

Argon2id hashes, HttpOnly cookies, Secure cookies in production, SameSite=Lax,
CSRF checks, explicit CORS, trusted-host validation, session expiry/revocation,
ownership checks, and admin authorization remain enabled. Separate frontend/API
origins require credentialed HTTPS requests and exact `CORS_ORIGINS`; verify the
chosen browser topology before launch. The API uses `--no-proxy-headers`, so do
not trust arbitrary forwarded headers.

For a placement demo, prefer controlled offline-provisioned accounts and keep
public registration disabled or tightly rate-limited. There is no integrated
password-reset or account-deletion workflow, so document an operator contact and
retention policy before opening registration. Never share writable credentials.
The in-memory rate limiter is intentionally single-process; run one Uvicorn
worker/instance until a measured scaling need justifies a shared store.

## Rehearsal and smoke checks

The permitted native rehearsal uses only a disposable PostgreSQL database and
test credentials:

1. Install the pinned backend and frontend dependencies.
2. Confirm the exact disposable database identity.
3. Apply migrations through `0010` and load only the approved synthetic fixture.
4. Start Uvicorn and serve the Vite production build locally.
5. Check `/api/v1/health/live`, `/api/v1/health/ready`, stock search/history,
   authentication, watchlists, portfolio BUY/SELL, P&L, refresh, and graceful
   restart persistence.
6. Run `backend/app/scripts/smoke_test.py` against localhost and inspect browser
   console/network output.

Never point rehearsal commands at `marketmitra`, `marketmitra_demo`,
`marketmitra_auth_ci`, or another persistent database.

## Backup, restore, monitoring, and rollback

Before any production migration, create a custom-format backup:

```powershell
pg_dump --format=custom --file <protected-path> $env:DATABASE_URL
pg_restore --list <protected-path>
```

Store the archive outside the repository, record its SHA-256, and rehearse
restore into a disposable database first. Paid managed tiers may provide
automated backups/PITR; free tiers may expire, pause, or omit backups, so they
are not an acceptable sole recovery plan. Roll back application code by
redeploying the previous immutable commit. Treat schema downgrades as a
reviewed migration operation, never as an automatic startup action.

Monitor liveness/readiness, HTTP error rate, latency, database connections,
storage, provider costs, logs, and abuse/rate-limit events. Logs must not contain
passwords, session tokens, database URLs, or personal financial records. Rotate
secrets by adding a replacement credential, restarting, verifying readiness,
then revoking the old credential.

## Stage 5 approval checklist

Before public deployment, obtain explicit approval for: provider/account choice,
payment (if any), database creation and region, frontend/API origins, domain and
TLS, synthetic-only versus licensed data, registration/account policy, backup
destination, secret values, and the first deployment. Then perform a staged
smoke test and retain a rollback record.

No public or billable resource was created for Stage 4.
