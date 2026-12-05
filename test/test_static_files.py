"""Static downloads stay fresh even when browsers send old cache validators."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from source.main import _UncachedStaticFiles


@pytest.mark.parametrize("method", ["GET", "HEAD"])
@pytest.mark.parametrize(
    ("request_header", "response_header"),
    [("If-None-Match", "etag"), ("If-Modified-Since", "last-modified")],
)
def test_static_download_ignores_cached_validators(
    tmp_path: Path, method: str, request_header: str, response_header: str
) -> None:
    asset = tmp_path / "app.js"
    asset.write_bytes(b"original")
    app = FastAPI()
    app.mount("/static", _UncachedStaticFiles(directory=tmp_path))

    with TestClient(app) as client:
        initial = client.get("/static/app.js")
        assert initial.status_code == 200
        assert initial.content == b"original"
        validators = {request_header: initial.headers[response_header]}

        unchanged = client.request(method, "/static/app.js", headers=validators)
        assert unchanged.status_code == 200
        assert unchanged.headers["cache-control"] == "no-store"
        assert unchanged.content == (b"original" if method == "GET" else b"")

        asset.write_bytes(b"updated")
        updated = client.request(method, "/static/app.js", headers=validators)
        assert updated.status_code == 200
        assert updated.headers["cache-control"] == "no-store"
        assert updated.content == (b"updated" if method == "GET" else b"")
