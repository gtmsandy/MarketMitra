# MarketMitra interview guide

This guide describes the implementation on the Stage 5 release baseline. It is deliberately specific to this repository: names below are source files, Python functions, TypeScript modules, routes, migrations, or database tables that can be inspected in the code. “Could” and “next” describe future work, not shipped behavior.

## 1. The story in three lengths

### 30 seconds

“MarketMitra is a React and FastAPI application for NEPSE-oriented research. It combines historical market analytics, a screener, charts and private watchlists with an owner-scoped portfolio ledger. I used PostgreSQL and Alembic for durable data, Argon2id and opaque cookie sessions for identity, and Decimal arithmetic for portfolio accounting. The public demo uses explicitly labelled synthetic or historical observations; it does not pretend to be a live trading system.”

### 60 seconds

“The user can browse market overview, movers, sectors, heatmaps, screeners and stock history without logging in. A registered investor gets a CSRF-protected session, watchlists and a portfolio where immutable BUY and SELL rows are replayed into holdings and P&L. The React/Vite frontend talks to versioned FastAPI endpoints, while the backend isolates market access behind providers and persists through SQLAlchemy models and Alembic migrations. Security includes Argon2id password hashes, hashed session verifiers, HttpOnly cookies, ownership checks, rate limits and an admin dependency. GitHub Actions runs safe backend, native PostgreSQL, frontend, browser, dependency-audit and deployment-artifact jobs.”

### Two minutes

“I built MarketMitra to make several investor questions explainable in one place: what moved, how a stock behaved historically, and how a hypothetical trade changes cost basis. `frontend/src/App.tsx` routes public pages and protected workspace pages. Market clients in `frontend/src/api` call `/api/v1`; `PriceChart.tsx` renders OHLCV and overlays calculated by `technical/indicators.ts`. The backend composes routers in `backend/app/api/router.py`, validates payloads with Pydantic, and obtains market data through mock, PostgreSQL and replay providers. Alembic revisions 0001–0010 create market, identity, watchlist and portfolio tables.

Identity is intentionally server-side. `identity/security.py` uses Argon2id; `identity/service.py` creates opaque random session and CSRF secrets but stores only SHA-256 verifiers. `auth.py` sets an HttpOnly SameSite cookie and requires an allowed Origin plus `X-CSRF-Token` for mutations. `CurrentIdentity` and `AdminIdentity` dependencies prevent unauthorised access, and every watchlist/portfolio query includes the authenticated owner. A portfolio is an append-only ledger: each transaction has a deterministic order and idempotency key, and `portfolio_accounting.py` replays Decimal quantities in chronological order. BUY fees increase carrying cost; SELL fees reduce proceeds; a SELL cannot exceed current holdings. The deployment uses a restricted Supabase runtime role and certificate-verified pooler connection. CI proves the release against disposable PostgreSQL databases and synthetic fixtures, while production smoke checks are separate from authenticated write tests.”

## 2. Repository map

| Path | Responsibility |
| --- | --- |
| `backend/app/main.py` | FastAPI application, middleware, startup and SPA/static handling. |
| `backend/app/api/router.py` | Mounts auth, health, market, stocks, watchlist, portfolio and WebSocket routers. |
| `backend/app/api/routes/` | HTTP contracts; `auth.py`, `market.py`, `stocks.py`, `watchlists.py`, `portfolios.py`, `health.py`. |
| `backend/app/core/config.py` | Environment parsing and fail-closed production validation. |
| `backend/app/db/models.py` | SQLAlchemy tables, foreign keys, checks, indexes and unique constraints. |
| `backend/app/identity/` | Passwords, sessions, CSRF, role checks, audit events and provisioning. |
| `backend/app/services/` | Market, portfolio, accounting, freshness and live-state orchestration. |
| `backend/app/providers/` | Mock, PostgreSQL, replay and future authorized live-provider adapters. |
| `backend/app/ingestion/` | Fixture sources, validation and guarded ingestion services. |
| `backend/app/scripts/` | Explicit operator commands for seeding, provenance checks, migrations and smoke tests. |
| `backend/alembic/versions/` | Ordered schema history through `0010_add_portfolios.py`. |
| `frontend/src/pages/` | Dashboard, market views, screener, stock detail, auth, watchlists and portfolio screens. |
| `frontend/src/components/` | Shared header, cards, tables, charts, loading and error states. |
| `frontend/src/api/` | Typed market, auth, watchlist, portfolio and health clients. |
| `frontend/src/auth/` | `AuthContext`, hooks and session state. |
| `frontend/src/technical/indicators.ts` | Deterministic SMA, EMA, RSI, MACD and Bollinger calculations. |
| `frontend/e2e/` | Playwright public, responsive and authenticated browser journeys. |
| `.github/workflows/ci.yml` | Six-job verification pipeline using native disposable PostgreSQL. |
| `provenance/` and `docs/data-provenance.md` | Manifest, checksum and publication-policy evidence. |

## 3. Architecture and request flow

The browser renders React components and sends credentialed REST calls to FastAPI. FastAPI dependencies validate request models, resolve the current identity and open a SQLAlchemy session. A service selects a provider or repository, then maps domain data into explicit response models. PostgreSQL stores durable state; Alembic is the only supported schema evolution path.

The optional `/api/v1/ws/market` route is a future real-time seam. The deployed product currently communicates historical/synthetic freshness rather than claiming a live quotation.

## 4. API surface

Public routes include `/api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready`, `/api/v1/market/overview`, `/market/gainers`, `/market/losers`, `/market/most-active`, `/market/breadth`, `/market/sectors`, `/market/heatmap`, `/stocks`, `/stocks/screener`, `/stocks/{symbol}`, `/stocks/{symbol}/history`, and `/stocks/{symbol}/intraday`.

Identity routes under `/api/v1/auth` are `POST /register`, `POST /login`, `GET /session`, `GET /profile`, `PATCH /profile`, `POST /logout`, `POST /logout-all`, and `GET /admin`. Watchlist routes under `/api/v1/watchlists` support list/create/get/rename/delete and item add/remove. Portfolio routes under `/api/v1/portfolios` support create/list/get/rename/archive, transaction create/list, holdings, summary and sector allocation.

## 5. Data model and migrations

`instruments` is the security catalogue. `daily_prices` stores one OHLCV row per `(symbol, date)` and cascades when an instrument is removed. `market_snapshots` stores market-wide captures. `live_quotes` has a unique `(symbol, timestamp)` key and provider metadata. `ingestion_runs` records source, counts, status and errors.

`users` has normalized unique email, `USER`/`ADMIN` role and `ACTIVE`/`DISABLED` state checks. `sessions` stores hashed token/CSRF verifiers, idle and absolute expiry, revocation and rotation predecessor. `security_audit_events` is append-only evidence with actor/target/session references. `watchlists` is unique per `(owner_id, name)`; `watchlist_items` is unique per `(watchlist_id, symbol)`. `portfolios` are NPR-only, owner-scoped and uniquely named among active portfolios. `portfolio_transactions` uses `NUMERIC(24,8)`, BUY/SELL checks, positive quantity/price, non-negative fees, deterministic `(trade_date, trade_sequence)` ordering and `(portfolio_id, idempotency_key)` uniqueness.

Migrations are incremental: `0001_initial_schema`, `0002_add_ingestion_runs`, `0003_make_snapshot_metrics_nullable`, `0004_add_live_quotes`, `0005_add_live_quotes_unique_constraint`, `0006_add_security_type_to_instruments`, `0007_add_ohlc_quality_metadata`, `0008_add_identity_foundation`, `0009_add_watchlists`, and `0010_add_portfolios`.

## 6. Identity, authorization and CSRF

`hash_password()` uses Argon2id with bounded password validation. `generate_secret()` uses 32 random bytes. The session cookie is named `marketmitra_session`, scoped to `/api/v1`, HttpOnly and SameSite=Lax; production additionally sets Secure. `resolve_session()` rejects revoked or expired rows, and `rotate_session()` creates a successor while preserving an audit trail. The service limits active sessions to five.

Mutating auth routes call `_authenticated_mutation()` in `auth.py`; it requires both an Origin in configured `CORS_ORIGINS` and a matching `X-CSRF-Token`. `CurrentIdentity` resolves a valid session. `require_admin()` wraps it for the admin route. Generic `AUTHENTICATION_FAILED` responses avoid account enumeration and the in-memory limiter returns 429 with `Retry-After`.

## 7. Watchlists and ownership

`watchlists.py` resolves resources through `_owned()`, which filters by `identity.user.id`. That means possessing another watchlist UUID is insufficient. Database foreign keys protect user and instrument references; unique constraints make duplicate symbols harmlessly rejectable. The same pattern is used for portfolio resources.

## 8. Portfolio accounting, with numbers

`portfolio_accounting.py` replays transactions in `(trade_date, trade_sequence, id)` order. For a BUY, gross cost is `quantity * unit_price + fees`; carrying cost and average cost are updated using `Decimal`. For a SELL, cost basis is `quantity * current_average_cost`, proceeds are `quantity * unit_price - fees`, and realized P&L is proceeds minus cost basis. The service rejects overselling before persistence and the API returns the existing row for a matching idempotency key/fingerprint.

Example: buy 10 shares at NPR 100 with NPR 10 fees, then buy 5 at NPR 120 with NPR 5 fees. Carrying cost is `1,010 + 605 = NPR 1,615`, quantity is 15 and average cost is `NPR 107.66666667`. Sell 8 at NPR 130 with NPR 8 fees: proceeds are `1,032`, cost basis is `861.33333336`, so realized P&L is approximately `NPR 170.66666664`; seven shares remain with carrying cost approximately `NPR 753.66666669`. A later market price supplies market value and unrealized P&L; if no eligible price exists, the summary reports incomplete valuation rather than inventing one.

## 9. Historical data and indicators

Ingestion is explicit and guarded. Sources such as `staging_fixture.py` and `technical_fixture.py` are validated against versioned manifests and SHA-256 digests before writing. Synthetic rows are labelled; they are not live market data. The importer is idempotent through natural keys and records `ingestion_runs` counts.

`calculateTechnicalIndicators()` sorts by date before calculating. SMA and Bollinger Bands require a complete rolling window. EMA seeds with a simple average, then applies the standard smoothing factor. RSI uses Wilder-style averaged gains/losses after its period of changes. MACD subtracts the slow EMA from the fast EMA and then applies a signal EMA. Any null close resets the relevant run, producing warm-up nulls rather than look-ahead values. Availability messages expose the required consecutive observations.

## 10. Deployment and operations

Render runs one native FastAPI service that serves the built frontend and `/api/v1` from one HTTPS origin. Supabase PostgreSQL is accessed through the approved session pooler with `sslmode=verify-full` and a platform-managed `PGSSLROOTCERT`. The restricted runtime role is non-superuser and cannot create roles/databases or bypass RLS. The protected initialization workflow is manual-only and dry-run by default; startup never migrates or seeds.

Stage 5 production smoke testing verified readiness and public market/history responses. Authenticated write journeys and backup/restore were executed against disposable synthetic PostgreSQL environments in CI, not against a production backup. This distinction is intentional.

## 11. Trade-offs and limits

The modular monolith keeps deployment and debugging simple. Provider interfaces leave a live adapter seam without coupling the UI to a vendor. PostgreSQL constraints complement application checks, while Decimal avoids binary floating-point money errors. The current in-memory rate limiter is single-process, the WebSocket/live path is optional, public data is synthetic/historical by default, and there is no integrated password-reset delivery or account-deletion workflow. Horizontal scaling would require shared rate-limit/session coordination and measured connection-pool tuning.

## 12. Interview question bank

Answers are short enough to speak first; expand with the named file when asked for evidence.

### Beginner (1–25)

1. **What problem does MarketMitra solve?** It puts market research and hypothetical portfolio accounting in one explainable workspace.
2. **Who is the user?** A NEPSE-oriented investor researching historical or approved synthetic observations.
3. **What is the frontend stack?** React, TypeScript and Vite.
4. **What is the backend stack?** FastAPI, Pydantic, SQLAlchemy and Python.
5. **Why PostgreSQL?** It gives durable relational constraints for identities, market rows and ledgers.
6. **Why Alembic?** It makes schema changes ordered, reviewable and repeatable.
7. **Where are routes mounted?** `backend/app/api/router.py` mounts route modules under `/api/v1` in `main.py`.
8. **What is the public landing route?** React’s `/` renders `DashboardPage`.
9. **How does a stock detail page load data?** `StockDetailPage` calls the typed stock client for detail and history.
10. **What does the screener validate?** Pydantic checks bounds and ensures min values do not exceed max values.
11. **What is a watchlist?** A private named collection of instrument symbols owned by one user.
12. **What is a portfolio?** An owner-scoped ledger whose holdings are derived from transactions.
13. **Why label synthetic data?** A demo row must not be mistaken for a current market quote.
14. **What does `/health/live` mean?** The process is alive; it is not proof that dependencies are ready.
15. **What does `/health/ready` mean?** Required runtime configuration, database connectivity and migration state are ready.
16. **What is the current Alembic head?** `0010_add_portfolios`.
17. **What is a provider?** A backend implementation that supplies market observations behind a stable service interface.
18. **Why keep a mock provider?** It makes local UI work deterministic and cheap.
19. **What is the current live-data position?** No licensed live provider is activated by default.
20. **Which UI pages are protected?** Profile, watchlists, portfolio and admin require authenticated session state.
21. **What is the main API prefix?** `/api/v1`.
22. **What is the cookie name?** `marketmitra_session`.
23. **What does HttpOnly do?** It prevents browser JavaScript from reading the session cookie.
24. **Why is the project not a broker?** Transactions are analysis records, not orders sent to an exchange.
25. **What is the deployment URL?** `https://marketmitra-api-lyx3.onrender.com`.

### Intermediate (26–60)

26. **How is email uniqueness enforced?** A normalized-email check plus `uq_users_email` in the database.
27. **How are session tokens stored?** The raw token stays with the browser; the database stores a SHA-256 verifier.
28. **Why rotate sessions?** Rotation limits replay value and records predecessor relationships.
29. **What expires a session?** Idle expiry, absolute expiry or explicit revocation.
30. **How is CSRF checked?** Allowed Origin and the header token must both match the stored verifier.
31. **Why is CORS explicit?** Credentialed browsers must be restricted to known origins.
32. **How does admin authorization work?** `require_admin()` checks the resolved identity’s role server-side.
33. **Can a frontend hide an admin button safely?** No; the backend dependency is the security boundary.
34. **How do watchlists prevent IDOR?** `_owned()` filters the requested UUID by the current user ID.
35. **How are duplicate watchlist symbols prevented?** A `(watchlist_id, symbol)` unique constraint.
36. **Why is portfolio currency constrained to NPR?** The first release defines one explicit base-currency policy.
37. **What makes a transaction immutable?** The API appends rows; holdings are replayed rather than edited in place.
38. **What is idempotency?** A repeated request key returns the original transaction instead of inserting a duplicate.
39. **What orders transactions?** `trade_date`, `trade_sequence` and a deterministic ID tie-breaker.
40. **Why use Decimal?** Binary floats can misrepresent monetary fractions.
41. **How are buy fees treated?** They are capitalized into carrying cost.
42. **How are sell fees treated?** They are deducted from proceeds.
43. **What blocks an oversell?** Replay checks available quantity before accepting a SELL.
44. **What is realized P&L?** Net sell proceeds minus the average-cost basis of shares sold.
45. **What is unrealized P&L?** Current eligible market value minus remaining carrying cost.
46. **What happens without a price?** Valuation is marked incomplete; no price is invented.
47. **How does the UI know indicator availability?** The calculator returns required periods and consecutive-valid-data messages.
48. **How does SMA handle nulls?** It resets its rolling window and emits null until a full valid window exists.
49. **How is EMA seeded?** With a simple average of the first period, then smoothing.
50. **How does RSI start?** It needs a period of price changes, so the first values are warm-up nulls.
51. **What is MACD?** Fast EMA minus slow EMA, plus a signal EMA and histogram.
52. **What are Bollinger Bands?** Rolling mean plus/minus a configured standard-deviation multiple.
53. **How is look-ahead avoided?** Inputs are sorted and each output uses only the current and prior window.
54. **What is an ingestion run?** An audit row containing source, status and accepted/skipped/rejected counts.
55. **How is fixture integrity checked?** The manifest and artifact SHA-256 are validated before ingestion.
56. **What does idempotent fixture import mean?** Repeating the same natural keys inserts zero duplicates.
57. **Why is a market snapshot separate from a price bar?** One is market-wide; the other belongs to an instrument/session.
58. **Why does `live_quotes` include provider metadata?** It preserves source attribution for future live or replay feeds.
59. **What does production config reject?** Local databases, placeholder credentials, non-HTTPS origins and unencrypted PostgreSQL URLs.
60. **Why one Uvicorn worker?** The in-memory limiter is process-local, so scaling it requires a shared coordination design.

### Advanced follow-ups (61–90)

61. **Why hash a session instead of encrypting it?** The server only needs equality checking, so a one-way verifier reduces breach impact.
62. **Why use both cookie and CSRF token?** HttpOnly cookies resist script theft; the separate header token prevents cross-site form replay.
63. **What does SameSite=Lax not solve?** It is not a substitute for Origin and CSRF verification on credentialed mutations.
64. **What is the session concurrency policy?** Five active sessions per user; oldest sessions are revoked when the limit is exceeded.
65. **How are password errors kept generic?** Login returns one authentication-failed contract for unknown email and wrong password.
66. **Why audit security events?** Registration, login, rotation, revocation and admin actions need append-only evidence.
67. **What is the database ownership boundary?** Foreign keys and owner filters protect application objects; Supabase RLS/runtime role adds a deployment boundary.
68. **Why keep RLS separate from Alembic?** The hosted security migration is an operational platform boundary, not an application schema revision.
69. **What would a compromised runtime role be unable to do?** It cannot create roles/databases or bypass RLS, and public direct grants are revoked.
70. **Why verify `sslmode=verify-full`?** Encryption without certificate/hostname verification can still permit a man-in-the-middle.
71. **Why is the CA certificate a secret-store file?** It is configuration material that must not be committed or embedded in a build artifact.
72. **What did CI’s backup test prove?** A custom-format dump restored into a separate disposable database; it did not prove a production backup exists.
73. **How would you scale rate limiting?** Move counters to a shared, trusted store and preserve client identity only at a trusted proxy.
74. **How would you scale database connections?** Measure pool saturation, cap per-process pools and use a pooler without weakening transaction semantics.
75. **Why not store holdings as mutable rows?** Replay from an append-only ledger is auditable and deterministic.
76. **What is the transaction race risk?** Concurrent writes must serialize replay/oversell validation; the service and database constraints are the current boundary.
77. **How would you strengthen concurrency?** Lock the portfolio’s transaction stream or use a serializable/retry strategy, then add a regression test.
78. **Why does idempotency include a fingerprint?** Reusing a key with a different payload must be a conflict, not a silent mutation.
79. **How is valuation freshness communicated?** Services return observation dates, stale symbols and valuation status.
80. **Why can a chart have warm-up nulls?** Indicators mathematically require enough prior observations; showing null is more honest than backfilling.
81. **What does a null close do to EMA state?** It resets the state so missing data cannot bridge two unrelated runs.
82. **How would you add a real provider?** Implement the provider interface, document authorization/provenance, map into canonical observations and keep the UI contract unchanged.
83. **Why is replay useful?** It exercises live-state plumbing deterministically without claiming real-time market truth.
84. **What is the most important deployment guard?** Initialization is a protected, explicit workflow; startup cannot silently migrate or seed.
85. **How do you distinguish smoke and acceptance tests?** Public production health/market reads are smoke tests; authenticated writes and backup restore run in disposable environments.
86. **What would you monitor first?** Readiness, error rate, latency, DB connections, rate-limit events, storage and provider cost.
87. **What is a known product limitation?** No integrated password-reset delivery or account-deletion workflow exists.
88. **What is a known infrastructure limitation?** Free services can sleep or pause; the current limiter is single-process.
89. **What is the safest rollback?** Redeploy the prior immutable application commit; schema downgrade remains a reviewed operation.
90. **What would you build next?** Only after measured need: shared rate limiting, stronger transaction concurrency controls, licensed live data and operational account lifecycle workflows.

## 13. Resume bullets

- Built a React/TypeScript and FastAPI NEPSE research workspace with market overview, screener, sector/heatmap analytics, historical OHLCV charts, watchlists and portfolio accounting.
- Implemented Argon2id identity, opaque hashed session/CSRF verifiers, HttpOnly cookie sessions, role-based authorization, owner isolation and Decimal-based weighted-average portfolio P&L.
- Delivered Alembic/PostgreSQL persistence and a six-job GitHub Actions pipeline covering native migration/fixture tests, authenticated Playwright journeys, frontend quality, dependency auditing and deployment artifacts.

These bullets intentionally omit users, returns, throughput and live-provider claims that are not evidenced by the repository.

## 14. Evidence checklist

- **Implemented vs proposed:** Provider interfaces and WebSocket plumbing exist; licensed live NEPSE connectivity is not activated.
- **Production vs isolated:** Render readiness and public reads were smoke-tested in production; authenticated writes and dump/restore were disposable CI rehearsals.
- **Data:** Checked-in fixtures are synthetic and provenance-manifested; no claim of redistribution rights for genuine NEPSE data is made.
- **Secrets:** Passwords, database URLs, CA certificates and session tokens are platform/local secret material and are absent from this guide.
- **Release:** The six-job post-merge CI run was `49145167399`; inspect `.github/workflows/ci.yml` for the exact commands and allowlists.
