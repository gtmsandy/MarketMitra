# MarketMitra

MarketMitra is an interview-ready NEPSE research and portfolio analytics application. It helps an investor understand historical market conditions, compare securities, maintain a private watchlist, and replay hypothetical portfolio transactions without presenting synthetic data as live market data.

**Live demonstration:** [marketmitra-api-lyx3.onrender.com](https://marketmitra-api-lyx3.onrender.com)

## Why it exists

Investors often need several small answers together: What moved today? Which sector is stronger? What has a stock done over time? What would a buy or sell have done to my cost basis? MarketMitra turns those questions into one readable workspace with explicit observation dates, freshness, provenance, and ownership boundaries.

## What is implemented

- Public market overview, breadth, gainers, losers, most-active securities, sector performance, heatmap, search, screener, stock detail and historical OHLCV charts.
- Candlestick/line views, volume, SMA, EMA, RSI, MACD and Bollinger Bands calculated in `frontend/src/technical/indicators.ts`.
- Registration, login, profile, logout, session rotation/revocation and admin authorization.
- Private watchlists with create, rename, add/remove symbol and delete operations.
- Owner-scoped portfolios with immutable BUY/SELL transactions, idempotency keys, weighted-average cost, realized/unrealized P&L and stale-price metadata.
- Responsive React UI, keyboard-friendly navigation and an optional WebSocket seam for a future authorized live provider.

Current deployments use historical or synthetic observations. The application does not claim a live NEPSE feed by default.

## Technology and architecture

```text
React + TypeScript + Vite
             | versioned REST/WS API
FastAPI + Pydantic + SQLAlchemy + provider interface
             |
PostgreSQL + Alembic
```

The frontend calls `/api/v1`; market access is behind provider implementations (`mock_market.py`, `postgres_market.py`, `replay.py`, and the live-provider seam). FastAPI owns validation, authorization and persistence. Alembic migrations are the schema source of truth.

### Database overview

The current schema (Alembic head `0010`) includes `instruments`, `daily_prices`, `market_snapshots`, `live_quotes`, `ingestion_runs`, `users`, `sessions`, `security_audit_events`, `watchlists`, `watchlist_items`, `portfolios`, and `portfolio_transactions`. Foreign keys enforce ownership and instrument relationships; unique constraints prevent duplicate price keys, watchlist items and portfolio idempotency keys. Portfolio money and quantities use PostgreSQL `NUMERIC(24,8)` and Python `Decimal`.

### Authentication and security

`backend/app/identity/security.py` uses Argon2id password hashes and 256-bit opaque secrets. Only SHA-256 verifiers are stored for session and CSRF secrets. Sessions are HttpOnly, SameSite=Lax cookies (Secure in production), expire on idle and absolute limits, rotate on validation, and can be revoked. Mutating requests require an allowed Origin and `X-CSRF-Token`. `CurrentIdentity` and `AdminIdentity` dependencies enforce server-side authorization; resource queries also enforce owner IDs. Generic login errors, authentication rate limiting, trusted-host checks, explicit CORS, security headers and production fail-closed configuration are implemented.

The deployed Supabase boundary additionally uses a restricted `marketmitra_runtime` role, RLS and revoked direct table grants. Its credential and CA certificate are platform secrets, never repository files.

## Local execution (without Docker)

Use Python 3.14, Node.js 24 and a disposable PostgreSQL database for any write or migration test. Never point a rehearsal at a personal or production database.

```powershell
# terminal 1: backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # edit with safe local values; keep it untracked
# For a no-database UI smoke run, set MARKET_DATA_SOURCE=mock.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# terminal 2: frontend
cd frontend
npm ci
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000'
npm run dev -- --host 127.0.0.1 --port 5173
```

For PostgreSQL integration, verify `current_database()` and `current_user`, then run `python -m alembic upgrade head` only against the approved disposable target. Readiness is `http://127.0.0.1:8000/api/v1/health/ready`.

## Testing and CI evidence

```powershell
cd backend
python -m pytest tests --ignore=tests/test_pre_production_gate.py --ignore=tests/test_postgres_api.py
cd ..\frontend
npm ci
npm test
npm run lint
npm run typecheck:app
npm run typecheck:tooling
npm run typecheck:test
npm run build
npm run test:e2e
```

GitHub Actions preserves six checks: Backend safe tests, PostgreSQL integration, Frontend verification, Authenticated browser verification, Backend dependency audit, and Deployment artifact verification. Run `49145167399` passed all six after the Stage 5 release. The PostgreSQL job uses native ephemeral databases, Alembic, synthetic seeding, custom-format dump/restore, and API checks; it is not a production backup claim.

## Deployment

The public deployment is one native Render service serving the built React application and FastAPI API from one HTTPS origin. Supabase PostgreSQL is reached through the approved session pooler with `sslmode=verify-full` and `PGSSLROOTCERT`. Initialization is a protected, manual-only workflow; application startup never migrates or seeds. See [docs/deployment.md](docs/deployment.md) and [docs/runbooks/postgresql-backup-and-restore.md](docs/runbooks/postgresql-backup-and-restore.md).

## Data disclosure and limitations

Checked-in fixtures are deterministic fictional/synthetic data, labelled through the provenance manifests. They are suitable for demos and tests, not evidence of current NEPSE prices. No licensed live provider is activated, no brokerage order is placed, and no alerting, prediction, automated trading or password-reset delivery flow is implemented. The in-memory rate limiter is single-process. Free hosting can sleep or pause, and the CI backup/restore rehearsal is disposable rather than a verified production backup. A production account-deletion workflow and live-provider publication rights remain operational decisions.

## Further reading

- [Interview guide](docs/INTERVIEW_GUIDE.md)
- [Architecture notes](docs/architecture.md)
- [Data provenance](docs/data-provenance.md)
- [Technical analysis](docs/TECHNICAL_ANALYSIS.md)
- [Local demo](docs/LOCAL_DEMO.md)

MarketMitra is an independent educational project and does not imply NEPSE affiliation. It is not financial advice. No open-source license has been specified yet.
