from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.static_assets import HashedStaticFiles


def test_only_hashed_assets_receive_immutable_cache_control(tmp_path):
    for name in ("index-abcdefgh.js", "index-abcdefgh.css", "index.html", "plain.js"):
        (tmp_path / name).write_text("test", encoding="utf-8")
    app = FastAPI()
    app.mount("/assets", HashedStaticFiles(directory=tmp_path))
    client = TestClient(app)
    for name in ("index-abcdefgh.js", "index-abcdefgh.css"):
        response = client.get(f"/assets/{name}")
        assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
        cached = client.get(f"/assets/{name}", headers={"If-None-Match": response.headers["etag"]})
        assert cached.status_code == 304
        assert "immutable" in cached.headers["cache-control"]
    for name in ("index.html", "plain.js", "missing-abcdefgh.js"):
        assert "immutable" not in client.get(f"/assets/{name}").headers.get("cache-control", "")
