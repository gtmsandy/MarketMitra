from fastapi.testclient import TestClient

from app.main import app


def test_live_discovery_does_not_connect_to_database(monkeypatch):
    monkeypatch.setenv("MARKET_DATA_SOURCE", "postgres")
    monkeypatch.setenv("LIVE_MARKET_ENABLED", "false")
    monkeypatch.delenv("NEPSE_LIVE_API_URL", raising=False)
    monkeypatch.delenv("LIVE_MARKET_PROVIDER", raising=False)

    def forbidden(*args, **kwargs):
        raise AssertionError("Feature discovery must not create a database engine")

    monkeypatch.setattr("app.db.base.make_engine", forbidden)
    response = TestClient(app).get("/api/v1/health/live-config")
    assert response.status_code == 200
    assert response.json() == {"enabled": False, "configured": False}


def test_live_discovery_preserves_replay_configuration(monkeypatch):
    monkeypatch.setenv("LIVE_MARKET_ENABLED", "true")
    monkeypatch.setenv("LIVE_MARKET_PROVIDER", "replay")
    response = TestClient(app).get("/api/v1/health/live-config")
    assert response.json() == {"enabled": True, "configured": True}
