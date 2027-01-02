"""Pruebas locales del contrato y la descarga M2."""

import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

import src.downloader as downloader

URL = "https://books.toscrape.com/catalogue/example_1/index.html"
DOC = hashlib.sha256(URL.encode()).hexdigest()[:16]
HTML = "<!doctype html><html><p>£12.50</p></html>".encode()


def response(status=200, content=HTML, **headers):
    return SimpleNamespace(status_code=status, content=content,
                           headers={"Content-Type": "text/html", **headers})


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def manifest(root: Path):
    path = root / "urls.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(downloader.INPUT_FIELDS)
        writer.writerow([DOC, URL, "https://books.toscrape.com/index.html", "2027-01-02T00:00:00Z"])
    return path


def run(root, session, sleeps=None):
    return downloader.download_books(
        Path("urls.csv"), Path("books"), Path("crawl_log.csv"), root_dir=root,
        session=session, sleep_fn=(sleeps if sleeps is not None else []).append,
        now_fn=lambda: datetime(2027, 1, 2, tzinfo=timezone.utc),
    )


def test_download_and_resume(tmp_path):
    manifest(tmp_path)
    session = FakeSession(response())
    row = run(tmp_path, session)[0]
    assert row["status"] == "ok"
    assert (tmp_path / row["html_path"]).read_bytes() == HTML
    assert row["sha256"] == hashlib.sha256(HTML).hexdigest()
    with (tmp_path / "crawl_log.csv").open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == downloader.LOG_FIELDS
    assert run(tmp_path, FakeSession())[0]["status"] == "skipped"
    (tmp_path / "books" / f"{DOC}.html").write_bytes(b"corrupt")
    assert run(tmp_path, FakeSession(response()))[0]["status"] == "ok"


def test_retries_and_retry_after(tmp_path):
    manifest(tmp_path)
    sleeps = []
    session = FakeSession(requests.Timeout(), response(429, **{"Retry-After": "8"}), response())
    assert run(tmp_path, session, sleeps)[0]["status"] == "ok"
    assert sleeps == [1.0, 8.0]
    assert all(call[1]["allow_redirects"] is False for call in session.calls)


@pytest.mark.parametrize("reply, message", [
    (response(404), "HTTP 404"),
    (response(200, b'{"x": 1}', **{"Content-Type": "application/json"}), "Respuesta no HTML"),
    (response(302, **{"Location": "https://external.example/"}), "Redirección"),
])
def test_errors_without_external_requests(tmp_path, reply, message):
    manifest(tmp_path)
    session = FakeSession(reply)
    row = run(tmp_path, session)[0]
    assert row["status"] == "error" and message in row["error"]
    assert len(session.calls) == 1
    assert not (tmp_path / "books" / f"{DOC}.html").exists()


def test_write_failure(tmp_path, monkeypatch):
    manifest(tmp_path)
    original = downloader._atomic_write
    def fail_html(path, data):
        if path.suffix == ".html":
            raise OSError("disk full")
        original(path, data)
    monkeypatch.setattr(downloader, "_atomic_write", fail_html)
    row = run(tmp_path, FakeSession(response()))[0]
    assert row["status"] == "error" and "escritura" in row["error"]


def test_invalid_manifest_rejected_before_network(tmp_path):
    manifest(tmp_path)
    path = tmp_path / "urls.csv"
    path.write_text(path.read_text(encoding="utf-8").replace(DOC, "../escape"), encoding="utf-8")
    session = FakeSession()
    with pytest.raises(ValueError):
        run(tmp_path, session)
    assert not session.calls


def test_same_host_redirect(tmp_path):
    manifest(tmp_path)
    session = FakeSession(response(302, **{"Location": "next.html"}), response())
    row = run(tmp_path, session)[0]
    assert row["status"] == "ok" and row["final_url"].endswith("/next.html")
    assert len(session.calls) == 2
