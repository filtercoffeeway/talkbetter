"""Tests for how the built frontend is cached."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.static import FrontendFiles


def test_page_is_revalidated_and_assets_are_cached(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html></html>")
    (tmp_path / "assets" / "index-abc.js").write_text("1")
    app = FastAPI()
    app.mount("/", FrontendFiles(directory=tmp_path, html=True))
    client = TestClient(app)

    page = client.get("/")
    assert page.headers["cache-control"] == "no-cache"
    again = client.get("/", headers={"If-None-Match": page.headers["etag"]})
    assert again.status_code == 304
    assert again.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]
    missing = client.get("/assets/gone.js")
    assert missing.status_code == 404
    assert "cache-control" not in missing.headers
