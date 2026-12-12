# MarketMitra Architecture

## Architectural style

MarketMitra will begin as a **modular monolith**. The project will have one frontend application and one backend application, with clearly separated modules inside the backend. This keeps local development and deployment simple while preserving boundaries that support later growth.

The system supports a mock provider for development and a PostgreSQL-backed provider for historical market analytics. A real NEPSE provider remains a swappable future integration.

```text
Browser
  |
  v
React frontend
  |
  | HTTP API
  v
FastAPI backend
  |- API layer
  |- Domain/services layer
  |- Market data provider abstraction
  |- Mock Market Data Provider
  |- PostgreSQL Market Data Provider
  `- Repository abstractions
```

## Frontend and backend separation

The React frontend owns presentation, navigation, client-side interaction, and rendering of API responses. It must not fetch from a NEPSE source directly or contain provider-specific parsing logic.

The FastAPI backend owns stable public API contracts, request validation, response shaping, domain logic, market-data normalization, and provider selection. This boundary means the frontend can stay stable when mock data is replaced by real data or when persistence is introduced.

Initial backend endpoints should cover:

- Market overview
- Top gainers, losers, and most active stocks
- Stock search
- Stock detail
- Historical price data

## Provider abstraction

Market data is accessed through a provider interface defined around application needs rather than an external source's response format. A provider returns normalized domain data for overview metrics, stock rankings, instruments, stock details, and historical prices.

The first implementation is the Mock Market Data Provider. It should be deterministic enough for UI development and automated tests, while resembling realistic market data.

Later, a NEPSE provider can implement the same interface. Source-specific concerns—fetching, parsing, retries, mapping, and timestamps—remain inside that implementation. The API layer and frontend should not need to change merely because the provider changes.

## Database integration

PostgreSQL persistence sits behind repository interfaces so domain services do not depend directly on SQLAlchemy queries.

The likely initial persisted entities are:

- Instruments and sectors
- Market snapshots
- Daily historical price bars
- Data-source and freshness metadata

Database integration must preserve existing public API contracts. Migrations, indexes, validation, and retention decisions should be introduced together with the first persistence use case—not speculatively.

## Runtime boundaries

The application remains a modular monolith: one React frontend, one FastAPI backend and PostgreSQL persistence. Redis, Kafka, microservices and distributed workers are intentionally out of scope because the current investor workflows do not require them.

The backend also exposes a bounded WebSocket path for an authorized live provider or deterministic development replay. It is optional, disabled by default and does not replace the REST APIs used by the investor workspace. Current checked-in data remains synthetic or historical unless an explicitly authorized provider is configured.
