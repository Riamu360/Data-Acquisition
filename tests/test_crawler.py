"""Pruebas unitarias para el modulo M1 (src/crawler.py) con fixtures y mocks."""

import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path

import requests
from requests.adapters import BaseAdapter

from src.crawler import compute_doc_id, crawl_catalogue, normalize_url


def _make_page_html(books: list[tuple[str, str]], next_href: str | None = None) -> bytes:
    cards = "\n".join(
        f'<article class="product_pod"><h3><a href="{href}" title="{title}">{title}</a></h3></article>'
        for href, title in books
    )
    next_html = f'<li class="next"><a href="{next_href}">next</a></li>' if next_href else ""
    html = (
        "<!doctype html><html><head><meta charset='UTF-8' /></head><body>"
        f"{cards}<ul class='pager'>{next_html}</ul></body></html>"
    )
    return html.encode("utf-8")


class FakeResponse:
    def __init__(
        self,
        url: str,
        status_code: int = 200,
        content: bytes = b"",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.url = url
        self.status_code = status_code
        self.content = content
        self.headers = headers if headers is not None else {"Content-Type": "text/html"}


class FakeSession:
    def __init__(self, routes: dict[str, list[FakeResponse | Exception]]) -> None:
        self.routes = {k: list(v) for k, v in routes.items()}
        self.calls: list[str] = []
        self.allow_redirects_flags: list[bool] = []

    def get(self, url: str, headers=None, timeout=None, allow_redirects=True):  # noqa: ANN001
        self.calls.append(url)
        self.allow_redirects_flags.append(allow_redirects)
        queue = self.routes.get(url)
        if not queue:
            return FakeResponse(url=url, status_code=404, content=b"Not found")
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        return item


class RecordingRedirectAdapter(BaseAdapter):
    """Adaptador sin red de Requests que registra cada URL solicitada."""

    def __init__(self, responses: dict[str, tuple[int, dict[str, str], bytes]]) -> None:
        super().__init__()
        self.responses = responses
        self.requested_urls: list[str] = []

    def send(self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):  # noqa: ANN001
        self.requested_urls.append(request.url)
        status, headers, body = self.responses.get(
            request.url,
            (404, {"Content-Type": "text/html"}, b"<html>Not Found</html>"),
        )
        resp = requests.Response()
        resp.status_code = status
        resp.url = request.url
        resp.request = request
        resp.headers.update(headers)
        resp._content = body
        return resp

    def close(self) -> None:
        return None


def test_relative_pagination_and_manifest_schema(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    page2_url = "https://books.toscrape.com/catalogue/page-2.html"
    page3_url = "https://books.toscrape.com/catalogue/page-3.html"

    routes = {
        root_url: [
            FakeResponse(
                root_url,
                200,
                _make_page_html(
                    [("catalogue/a-light-in-the-attic_1000/index.html", "A Light in the Attic")],
                    next_href="catalogue/page-2.html",
                ),
            )
        ],
        page2_url: [
            FakeResponse(
                page2_url,
                200,
                _make_page_html(
                    [("in-her-wake_980/index.html", "In Her Wake")],
                    next_href="page-3.html",
                ),
            )
        ],
        page3_url: [
            FakeResponse(
                page3_url,
                200,
                _make_page_html(
                    [("../catalogue/frankenstein_20/index.html", "Frankenstein")],
                    next_href=None,
                ),
            )
        ],
    }
    session = FakeSession(routes)
    sleeps: list[float] = []
    urls_csv = tmp_path / "urls.csv"
    cat_dir = tmp_path / "catalogue"
    fixed_clock = lambda: datetime(2027, 1, 2, 12, 0, 0, tzinfo=timezone.utc)

    report = crawl_catalogue(
        start_url=root_url,
        output_urls_path=urls_csv,
        catalogue_dir=cat_dir,
        delay_seconds=1.0,
        session=session,
        sleep_fn=sleeps.append,
        now_fn=fixed_clock,
    )

    assert report.pages_visited == 3
    assert report.urls_found == 3
    assert report.duplicates_discarded == 0
    assert report.errors == []
    assert sleeps == [1.0, 1.0]
    assert (cat_dir / "page_001.html").exists()
    assert (cat_dir / "page_002.html").exists()
    assert (cat_dir / "page_003.html").exists()

    with urls_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert [r["source_url"] for r in rows] == [
        "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
        "https://books.toscrape.com/catalogue/in-her-wake_980/index.html",
        "https://books.toscrape.com/catalogue/frankenstein_20/index.html",
    ]
    assert rows[0]["doc_id"] == "8496bf8dba16cd78"
    assert rows[1]["doc_id"] == "b8d6b4a9b3a448f1"
    assert rows[2]["doc_id"] == "c76773d70b05a9d7"
    assert rows[1]["catalogue_url"] == page2_url
    assert all(r["discovered_at"] == "2027-01-02T12:00:00Z" for r in rows)


def test_duplicate_links_and_pagination_cycle_terminate(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    page2_url = "https://books.toscrape.com/catalogue/page-2.html"

    routes = {
        root_url: [
            FakeResponse(
                root_url,
                200,
                _make_page_html(
                    [
                        ("catalogue/book-one_1/index.html", "Book One"),
                        ("catalogue/book-one_1/index.html#reviews", "Book One Dup"),
                    ],
                    next_href="catalogue/page-2.html",
                ),
            )
        ],
        page2_url: [
            FakeResponse(
                page2_url,
                200,
                _make_page_html(
                    [("book-one_1/index.html", "Book One Again"), ("book-two_2/index.html", "Book Two")],
                    next_href="../index.html",
                ),
            )
        ],
    }
    report = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls.csv",
        catalogue_dir=tmp_path / "catalogue",
        delay_seconds=0.0,
        session=FakeSession(routes),
        sleep_fn=lambda _: None,
    )

    assert report.pages_visited == 2
    assert report.urls_found == 2
    assert report.duplicates_discarded == 2
    assert report.errors == []


def test_filters_external_media_and_category_links(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    routes = {
        root_url: [
            FakeResponse(
                root_url,
                200,
                _make_page_html(
                    [
                        ("https://external.example.org/book/index.html", "External"),
                        ("media/cover.jpg", "Image"),
                        ("catalogue/category/books/poetry_23/index.html", "Category"),
                        ("catalogue/valid-book_9/index.html", "Valid"),
                    ],
                    next_href="https://external.example.org/page-2.html",
                ),
            )
        ]
    }
    report = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls.csv",
        catalogue_dir=tmp_path / "catalogue",
        delay_seconds=0.0,
        session=FakeSession(routes),
        sleep_fn=lambda _: None,
    )

    assert report.pages_visited == 1
    assert report.urls_found == 1
    with (tmp_path / "urls.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["source_url"] for r in rows] == ["https://books.toscrape.com/catalogue/valid-book_9/index.html"]


def test_http_404_and_non_html_recorded_without_retry(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    missing_url = "https://books.toscrape.com/catalogue/page-2.html"
    session = FakeSession(
        {
            root_url: [
                FakeResponse(
                    root_url,
                    200,
                    _make_page_html([("catalogue/ok_1/index.html", "OK")], next_href="catalogue/page-2.html"),
                )
            ],
            missing_url: [FakeResponse(missing_url, 404, b"<html>404</html>")],
        }
    )
    sleeps: list[float] = []
    report = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls.csv",
        catalogue_dir=tmp_path / "catalogue",
        delay_seconds=1.0,
        max_retries=3,
        session=session,
        sleep_fn=sleeps.append,
    )

    assert report.pages_visited == 1
    assert report.urls_found == 1
    assert len(report.errors) == 1
    assert report.errors[0]["http_status"] == 404
    assert len(session.calls) == 2
    assert sleeps == [1.0]
    assert not (tmp_path / "catalogue" / "page_002.html").exists()


def test_non_html_content_type_and_external_redirect_rejected(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    json_url = "https://books.toscrape.com/catalogue/page-2.html"
    redir_url = "https://books.toscrape.com/catalogue/page-3.html"

    session = FakeSession(
        {
            root_url: [
                FakeResponse(
                    root_url,
                    200,
                    _make_page_html([("catalogue/ok_1/index.html", "OK")], next_href="catalogue/page-2.html"),
                )
            ],
            json_url: [
                FakeResponse(
                    json_url,
                    200,
                    b'{"not": "html"}',
                    headers={"Content-Type": "application/json"},
                )
            ],
        }
    )
    report_json = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls_json.csv",
        catalogue_dir=tmp_path / "cat_json",
        delay_seconds=0.0,
        session=session,
        sleep_fn=lambda _: None,
    )
    assert report_json.pages_visited == 1
    assert len(report_json.errors) == 1
    assert "no HTML" in report_json.errors[0]["error"]

    session_redir = FakeSession(
        {
            root_url: [
                FakeResponse(
                    "https://other-host.example/index.html",
                    200,
                    _make_page_html([("catalogue/ok_1/index.html", "OK")]),
                )
            ],
            redir_url: [],
        }
    )
    report_redir = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls_redir.csv",
        catalogue_dir=tmp_path / "cat_redir",
        delay_seconds=0.0,
        session=session_redir,
        sleep_fn=lambda _: None,
    )
    assert report_redir.pages_visited == 0
    assert len(report_redir.errors) == 1
    assert "fuera de alcance" in report_redir.errors[0]["error"]


def test_transient_429_respects_retry_after_and_timeout_exhausts(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    page2_url = "https://books.toscrape.com/catalogue/page-2.html"
    session = FakeSession(
        {
            root_url: [
                FakeResponse(root_url, 429, b"Too Many Requests", headers={"Retry-After": "5"}),
                FakeResponse(
                    root_url,
                    200,
                    _make_page_html([("catalogue/ok_1/index.html", "OK")], next_href="catalogue/page-2.html"),
                ),
            ],
            page2_url: [requests.Timeout("timed out")],
        }
    )
    sleeps: list[float] = []
    report = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls.csv",
        catalogue_dir=tmp_path / "catalogue",
        delay_seconds=1.0,
        max_retries=2,
        session=session,
        sleep_fn=sleeps.append,
    )

    assert report.pages_visited == 1
    assert report.urls_found == 1
    assert len(report.errors) == 1
    assert "timed out" in report.errors[0]["error"]
    assert 5.0 in sleeps


def test_normalize_url_preserves_query_and_doc_id_is_stable() -> None:
    u1 = normalize_url("HTTPS://Books.ToScrape.com/catalogue/item_1/index.html?page=2#sec")
    u2 = normalize_url("https://books.toscrape.com/catalogue/item_1/index.html?page=2")
    assert u1 == u2
    assert compute_doc_id(u1) == hashlib.sha256(u2.encode("utf-8")).hexdigest()[:16]


def test_external_redirect_never_requests_external_host(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    adapter = RecordingRedirectAdapter(
        {
            root_url: (
                302,
                {"Location": "https://external.example/index.html", "Content-Type": "text/html"},
                b"",
            ),
            "https://external.example/index.html": (
                200,
                {"Content-Type": "text/html"},
                _make_page_html([("book_1/index.html", "External Book")]),
            ),
        }
    )
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    report = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls.csv",
        catalogue_dir=tmp_path / "catalogue",
        delay_seconds=0.0,
        session=session,
        sleep_fn=lambda _: None,
    )

    assert adapter.requested_urls == [root_url]
    assert report.pages_visited == 0
    assert report.urls_found == 0
    assert len(report.errors) == 1
    assert "fuera de alcance" in report.errors[0]["error"]


def test_same_host_redirect_cycle_and_hop_limit(tmp_path: Path) -> None:
    root_url = "https://books.toscrape.com/index.html"
    moved_url = "https://books.toscrape.com/catalogue/page-1.html"
    hop_a = "https://books.toscrape.com/catalogue/hop-a.html"
    hop_b = "https://books.toscrape.com/catalogue/hop-b.html"

    # Redireccion valida dentro del mismo host manteniendo pausa real
    sleeps: list[float] = []
    session_ok = FakeSession(
        {
            root_url: [FakeResponse(root_url, 302, headers={"Location": "catalogue/page-1.html"})],
            moved_url: [
                FakeResponse(
                    moved_url,
                    200,
                    _make_page_html([("in-her-wake_980/index.html", "In Her Wake")]),
                )
            ],
        }
    )
    report_ok = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls_ok.csv",
        catalogue_dir=tmp_path / "cat_ok",
        delay_seconds=1.0,
        session=session_ok,
        sleep_fn=sleeps.append,
    )
    assert report_ok.pages_visited == 1
    assert report_ok.urls_found == 1
    assert report_ok.errors == []
    assert sleeps == [1.0]
    assert session_ok.allow_redirects_flags == [False, False]

    # Ciclo de redirecciones detectado sin bucle infinito
    session_cycle = FakeSession(
        {
            root_url: [FakeResponse(root_url, 302, headers={"Location": "catalogue/hop-a.html"})],
            hop_a: [FakeResponse(hop_a, 302, headers={"Location": "../index.html"})],
        }
    )
    report_cycle = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls_cycle.csv",
        catalogue_dir=tmp_path / "cat_cycle",
        delay_seconds=0.0,
        session=session_cycle,
        sleep_fn=lambda _: None,
    )
    assert report_cycle.pages_visited == 0
    assert len(report_cycle.errors) == 1
    assert "Ciclo de redireccion" in report_cycle.errors[0]["error"]

    # Limite maximo de 5 saltos de redireccion
    routes_limit = {
        root_url: [FakeResponse(root_url, 302, headers={"Location": "catalogue/hop-1.html"})],
        **{
            f"https://books.toscrape.com/catalogue/hop-{idx}.html": [
                FakeResponse(
                    f"https://books.toscrape.com/catalogue/hop-{idx}.html",
                    302,
                    headers={"Location": f"hop-{idx + 1}.html"},
                )
            ]
            for idx in range(1, 6)
        },
    }
    report_limit = crawl_catalogue(
        start_url=root_url,
        output_urls_path=tmp_path / "urls_limit.csv",
        catalogue_dir=tmp_path / "cat_limit",
        delay_seconds=0.0,
        session=FakeSession(routes_limit),
        sleep_fn=lambda _: None,
    )
    assert report_limit.pages_visited == 0
    assert len(report_limit.errors) == 1
    assert "Limite de redirecciones" in report_limit.errors[0]["error"]
