import pytest

from app.scripts.initialize_deployment import (
    DeploymentInitializationError,
    _approved_runtime_users,
    _url_identity,
    _verified_database_url,
)


def test_pooler_runtime_identity_accepts_postgres_alias() -> None:
    host, user = _url_identity(
        "postgresql://postgres.ovvhmswferqyicjhbfma:secret@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require",
        "ovvhmswferqyicjhbfma",
    )

    assert _approved_runtime_users(host, user, "ovvhmswferqyicjhbfma") == {
        "postgres",
        "postgres.ovvhmswferqyicjhbfma",
    }


def test_initializer_upgrades_encrypted_connection_to_certificate_verification() -> None:
    verified = _verified_database_url(
        "postgresql://postgres.ovvhmswferqyicjhbfma:secret@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require"
    )

    assert "sslmode=verify-full" in verified


def test_initializer_adds_certificate_verification_when_mode_is_omitted() -> None:
    verified = _verified_database_url(
        "postgresql://postgres.ovvhmswferqyicjhbfma:secret@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"
    )

    assert "sslmode=verify-full" in verified


def test_deployment_target_requires_approved_pooler_identity() -> None:
    with pytest.raises(DeploymentInitializationError):
        _url_identity(
            "postgresql://postgres:x@db.other-project.supabase.co:5432/postgres?sslmode=require",
            "ovvhmswferqyicjhbfma",
        )


def test_deployment_target_rejects_local_database() -> None:
    with pytest.raises(DeploymentInitializationError):
        _url_identity(
            "postgresql://postgres:x@127.0.0.1:5432/postgres?sslmode=require",
            "ovvhmswferqyicjhbfma",
        )


def test_deployment_target_requires_tls() -> None:
    with pytest.raises(DeploymentInitializationError):
        _url_identity(
            "postgresql://postgres:x@db.ovvhmswferqyicjhbfma.supabase.co:5432/postgres?sslmode=disable",
            "ovvhmswferqyicjhbfma",
        )
