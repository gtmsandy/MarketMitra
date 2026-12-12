"""Safely initialize the approved MarketMitra Supabase deployment database.

The command is intentionally opt-in.  It authorizes one Supabase project by
independent connection attributes, performs a read-only dry run by default,
and reuses the repository's Alembic, provenance, and ingestion components.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from sqlalchemy.engine import make_url

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select, text

from app.db.base import make_engine, make_session_factory
from app.db.models import DailyPrice, IngestionRun, Instrument, MarketSnapshot
from app.ingestion.service import IngestionService
from app.ingestion.sources.staging_fixture import StagingFixtureSource, load_staging_dataset
from app.ingestion.sources.technical_fixture import TechnicalFixtureSource, load_technical_dataset


class DeploymentInitializationError(RuntimeError):
    pass


def _url_identity(database_url: str, project_ref: str) -> tuple[str, str]:
    parsed = make_url(database_url)
    if parsed.drivername not in {"postgresql", "postgresql+psycopg2"}:
        raise DeploymentInitializationError("deployment initialization requires PostgreSQL")
    if parsed.host is None or parsed.database != "postgres":
        raise DeploymentInitializationError("deployment target must be the approved Supabase postgres database")
    sslmode = parsed.query.get("sslmode")
    if sslmode not in {None, "", "require", "verify-ca", "verify-full"}:
        raise DeploymentInitializationError("deployment database connection must require TLS")
    host = parsed.host.lower()
    user = parsed.username or ""
    direct_ok = host == f"db.{project_ref}.supabase.co" and user == "postgres"
    pooler_ok = host.endswith(".pooler.supabase.com") and user == f"postgres.{project_ref}"
    if not (direct_ok or pooler_ok):
        raise DeploymentInitializationError("database host and role do not identify the approved Supabase project")
    return host, user


def _verified_database_url(database_url: str) -> str:
    """Return an in-memory URL that always verifies the server certificate."""
    parsed = make_url(database_url)
    query = dict(parsed.query)
    if query.get("sslmode") not in {None, "", "require", "verify-ca", "verify-full"}:
        raise DeploymentInitializationError("deployment database connection must require TLS")
    query["sslmode"] = "verify-full"
    return parsed.set(query=query).render_as_string(hide_password=False)


def _approved_runtime_users(host: str, configured_user: str, project_ref: str) -> set[str]:
    """Return the PostgreSQL identities valid for the approved URL target."""
    if host.endswith(".pooler.supabase.com") and configured_user == f"postgres.{project_ref}":
        return {configured_user, "postgres"}
    return {configured_user}


def _paths() -> tuple[Path, Path, Path]:
    repo = Path(__file__).resolve().parents[3]
    return repo, repo / "provenance" / "deployment-manifest.json", repo / "provenance" / "technical-analysis-manifest.json"


def run(*, database_url: str, project_ref: str, apply: bool) -> dict[str, object]:
    if os.getenv("MARKETMITRA_DEPLOYMENT_INIT_AUTHORIZED", "").lower() not in {"1", "true", "yes"}:
        raise DeploymentInitializationError("explicit deployment initialization authorization is required")
    host, user = _url_identity(database_url, project_ref)
    verified_url = _verified_database_url(database_url)
    repo, baseline_manifest, technical_manifest = _paths()
    baseline = load_staging_dataset(baseline_manifest, require_publication_approved=True)
    technical = load_technical_dataset(technical_manifest, require_publication_approved=True)
    expected_instruments = len(baseline.instruments)
    expected_prices = sum(len(rows) for rows in baseline.prices.values())
    expected_prices += sum(len(rows) for rows in technical.dataset.prices.values())
    expected_snapshots = len(baseline.snapshots) + len(technical.dataset.snapshots)
    engine = make_engine(verified_url)
    try:
        with engine.connect() as connection:
            actual_db, actual_user = connection.execute(text("SELECT current_database(), current_user")).one()
        if actual_db != "postgres" or actual_user not in _approved_runtime_users(host, user, project_ref):
            raise DeploymentInitializationError("connected identity does not match the approved target")
        inspector = inspect(engine)
        current_tables = set(inspector.get_table_names())
        revision = None
        if "alembic_version" in current_tables:
            with engine.connect() as connection:
                revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        with make_session_factory(verified_url)() as session:
            counts = {
                "instruments": session.scalar(select(text("count(*)")).select_from(Instrument)) if "instruments" in current_tables else 0,
                "prices": session.scalar(select(text("count(*)")).select_from(DailyPrice)) if "daily_prices" in current_tables else 0,
                "snapshots": session.scalar(select(text("count(*)")).select_from(MarketSnapshot)) if "market_snapshots" in current_tables else 0,
                "ingestion_runs": session.scalar(select(text("count(*)")).select_from(IngestionRun)) if "ingestion_runs" in current_tables else 0,
            }
        result = {"target_host": host, "database": actual_db, "user": actual_user, "revision": revision or "none", "counts": counts, "planned_instruments": expected_instruments, "planned_prices": expected_prices, "planned_snapshots": expected_snapshots, "apply": apply}
        if not apply:
            return result
        if revision == "0010" and (
            counts["instruments"], counts["prices"], counts["snapshots"]
        ) == (expected_instruments, expected_prices, expected_snapshots):
            result["already_initialized"] = True
            return result
        config = Config(str(repo / "backend" / "alembic.ini"))
        os.chdir(repo / "backend")
        previous_database_url = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = verified_url
        try:
            command.upgrade(config, "0010")
        finally:
            if previous_database_url is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = previous_database_url
        with make_session_factory(verified_url)() as session:
            if counts["instruments"] == counts["prices"] == counts["snapshots"] == counts["ingestion_runs"] == 0:
                IngestionService(StagingFixtureSource(baseline), session).run()
            else:
                raise DeploymentInitializationError("existing records require an explicit reviewed reconciliation")
        with make_session_factory(verified_url)() as session:
            IngestionService(TechnicalFixtureSource(technical), session, validation_mode="historical").run()
        with make_session_factory(verified_url)() as session:
            result["counts"] = {"instruments": session.scalar(select(text("count(*)")).select_from(Instrument)), "prices": session.scalar(select(text("count(*)")).select_from(DailyPrice)), "snapshots": session.scalar(select(text("count(*)")).select_from(MarketSnapshot)), "ingestion_runs": session.scalar(select(text("count(*)")).select_from(IngestionRun))}
        return result
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="apply migrations and approved synthetic fixtures")
    args = parser.parse_args()
    try:
        report = run(database_url=os.environ.get("DATABASE_URL", ""), project_ref=os.environ.get("MARKETMITRA_SUPABASE_PROJECT_REF", ""), apply=args.apply)
    except Exception as exc:
        print(f"DEPLOYMENT INITIALIZATION FAILED: {exc}")
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
