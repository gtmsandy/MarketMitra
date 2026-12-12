import pytest

from app.scripts.initialize_deployment import DeploymentInitializationError, _url_identity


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
            "postgresql://postgres:x@db.ovvhmswferqyicjhbfma.supabase.co:5432/postgres",
            "ovvhmswferqyicjhbfma",
        )
