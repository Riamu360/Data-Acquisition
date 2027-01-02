"""Modulo M1: descubrimiento secuencial de URLs de fichas en Books to Scrape."""

from __future__ import annotations

import argparse
from collections import deque
import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import os
from pathlib import Path
import time
from typing import Any, Callable
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup
import requests


DEFAULT_START_URL = "https://books.toscrape.com/index.html"
DEFAULT_USER_AGENT = "DataAcquisitionCourseBot/1.0"
REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}
TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_REDIRECTS = 5
EXCLUDED_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
    ".css",
    ".js",
    ".pdf",
    ".zip",
)
URL_FIELDNAMES = ["doc_id", "source_url", "catalogue_url", "discovered_at"]


@dataclass
class CrawlReport:
    """Resumen de ejecucion del crawler de catalogo."""

    pages_visited: int = 0
    urls_found: int = 0
    duplicates_discarded: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    catalogue_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Devuelve una representacion serializable del resumen."""
        return {
            "pages_visited": self.pages_visited,
            "urls_found": self.urls_found,
            "duplicates_discarded": self.duplicates_discarded,
            "errors": self.errors,
            "catalogue_files": self.catalogue_files,
        }


def normalize_url(raw_url: str, base_url: str | None = None) -> str:
    """Resuelve enlaces relativos, elimina fragmentos y normaliza esquema y host."""
    resolved = urljoin(base_url, raw_url) if base_url else raw_url
    clean_url, _ = urldefrag(resolved.strip())
    parts = urlsplit(clean_url)
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path or "/"
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def compute_doc_id(normalized_url: str) -> str:
    """Calcula el identificador estable de 16 hexadecimales a partir de la URL."""
    return hashlib.sha256(normalized_url.encode("utf-8")).hexdigest()[:16]


def is_in_scope(
    url: str,
    allowed_scheme: str,
    allowed_netloc: str,
    *,
    allow_category_page: bool = False,
) -> bool:
    """Verifica que la URL pertenezca al dominio y no apunte a medios o externos."""
    parts = urlsplit(url)
    if parts.scheme.lower() != allowed_scheme.lower():
        return False
    if parts.netloc.lower() != allowed_netloc.lower():
        return False
    lower_path = parts.path.lower()
    if lower_path.startswith("/media/") or lower_path.startswith("/static/"):
        return False
    if lower_path.endswith(EXCLUDED_EXTENSIONS):
        return False
    if not allow_category_page and "/catalogue/category/" in lower_path:
        return False
    return True


def _parse_retry_after(header_value: str | None, now_fn: Callable[[], datetime]) -> float:
    if not header_value:
        return 0.0
    stripped = header_value.strip()
    try:
        return max(0.0, float(stripped))
    except ValueError:
        pass
    try:
        retry_dt = parsedate_to_datetime(stripped)
        if retry_dt.tzinfo is None:
            retry_dt = retry_dt.replace(tzinfo=timezone.utc)
        delta = (retry_dt.astimezone(timezone.utc) - now_fn()).total_seconds()
        return max(0.0, delta)
    except (TypeError, ValueError):
        return 0.0


def _is_html_response(response: requests.Response) -> bool:
    content_type = (response.headers.get("Content-Type") or "").lower()
    if not content_type:
        return True
    mime = content_type.split(";", 1)[0].strip()
    return mime in {"text/html", "application/xhtml+xml"}


def _atomic_write_bytes(target_path: Path, payload: bytes) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f".{target_path.name}.tmp.{os.getpid()}")
    try:
        with tmp_path.open("wb") as handle:
            handle.write(payload)
        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _atomic_write_urls_csv(target_path: Path, rows: list[dict[str, str]]) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f".{target_path.name}.tmp.{os.getpid()}")
    try:
        with tmp_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=URL_FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _fetch_with_retries(
    session: Any,
    url: str,
    *,
    allowed_scheme: str,
    allowed_netloc: str,
    delay_seconds: float,
    timeout_seconds: float,
    max_retries: int,
    user_agent: str,
    sleep_fn: Callable[[float], None],
    now_fn: Callable[[], datetime],
    has_made_request: bool,
    max_redirects: int = MAX_REDIRECTS,
) -> tuple[requests.Response | None, dict[str, Any] | None, bool]:
    """Ejecuta GET secuencial validando redirecciones antes de solicitar el destino."""
    headers = {"User-Agent": user_agent}
    current_url = url
    visited_redirects: set[str] = {current_url}
    redirect_hops = 0
    attempt = 0

    while True:
        if has_made_request and delay_seconds > 0:
            sleep_fn(delay_seconds)
        has_made_request = True

        try:
            response = session.get(
                current_url,
                headers=headers,
                timeout=timeout_seconds,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            error_msg = str(exc) or exc.__class__.__name__
            if attempt < max_retries:
                backoff = max(delay_seconds, float(2**attempt))
                sleep_fn(backoff)
                attempt += 1
                continue
            return None, {"url": current_url, "http_status": None, "error": error_msg}, has_made_request

        if response.status_code in REDIRECT_STATUS_CODES:
            location = (response.headers.get("Location") or "").strip()
            try:
                next_target = normalize_url(location, base_url=current_url) if location else ""
            except ValueError:
                next_target = ""
            if not next_target:
                return (
                    None,
                    {
                        "url": current_url,
                        "http_status": response.status_code,
                        "error": "Redireccion sin Location valido",
                    },
                    has_made_request,
                )
            if not is_in_scope(next_target, allowed_scheme, allowed_netloc, allow_category_page=False):
                return (
                    None,
                    {
                        "url": current_url,
                        "http_status": response.status_code,
                        "error": f"Redireccion fuera de alcance: {next_target}",
                    },
                    has_made_request,
                )
            if next_target in visited_redirects:
                return (
                    None,
                    {
                        "url": current_url,
                        "http_status": response.status_code,
                        "error": f"Ciclo de redireccion: {next_target}",
                    },
                    has_made_request,
                )
            if redirect_hops >= max_redirects:
                return (
                    None,
                    {
                        "url": current_url,
                        "http_status": response.status_code,
                        "error": f"Limite de redirecciones excedido ({max_redirects})",
                    },
                    has_made_request,
                )
            visited_redirects.add(next_target)
            redirect_hops += 1
            current_url = next_target
            attempt = 0
            continue

        final_url = normalize_url(getattr(response, "url", None) or current_url)
        if not is_in_scope(final_url, allowed_scheme, allowed_netloc, allow_category_page=False):
            return (
                None,
                {
                    "url": current_url,
                    "http_status": response.status_code,
                    "error": f"Redireccion fuera de alcance: {final_url}",
                },
                has_made_request,
            )

        if response.status_code == 200:
            if not _is_html_response(response):
                return (
                    None,
                    {
                        "url": current_url,
                        "http_status": 200,
                        "error": f"Content-Type no HTML: {response.headers.get('Content-Type')}",
                    },
                    has_made_request,
                )
            return response, None, has_made_request

        if response.status_code in TRANSIENT_STATUS_CODES and attempt < max_retries:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"), now_fn)
            backoff = max(delay_seconds, float(2**attempt), retry_after)
            sleep_fn(backoff)
            attempt += 1
            continue

        return (
            None,
            {"url": current_url, "http_status": response.status_code, "error": f"HTTP {response.status_code}"},
            has_made_request,
        )


def extract_catalogue_links(
    html_bytes: bytes,
    page_url: str,
    *,
    allowed_scheme: str,
    allowed_netloc: str,
) -> tuple[list[str], str | None]:
    """Extrae URLs normalizadas de fichas y el enlace next de paginacion."""
    soup = BeautifulSoup(html_bytes.decode("utf-8", errors="replace"), "lxml")

    book_urls: list[str] = []
    for anchor in soup.select("article.product_pod h3 a[href]"):
        href = anchor.get("href", "").strip()
        if not href:
            continue
        candidate = normalize_url(href, base_url=page_url)
        if is_in_scope(candidate, allowed_scheme, allowed_netloc, allow_category_page=False):
            book_urls.append(candidate)

    next_url: str | None = None
    next_anchor = soup.select_one("ul.pager li.next a[href]")
    if next_anchor is not None:
        href = next_anchor.get("href", "").strip()
        if href:
            candidate_next = normalize_url(href, base_url=page_url)
            if is_in_scope(candidate_next, allowed_scheme, allowed_netloc, allow_category_page=False):
                next_url = candidate_next

    return book_urls, next_url


def crawl_catalogue(
    start_url: str = DEFAULT_START_URL,
    output_urls_path: Path = Path("data/raw/urls.csv"),
    catalogue_dir: Path = Path("data/raw/catalogue"),
    *,
    delay_seconds: float = 1.0,
    timeout_seconds: float = 15.0,
    max_retries: int = 3,
    user_agent: str = DEFAULT_USER_AGENT,
    session: Any | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    now_fn: Callable[[], datetime] | None = None,
) -> CrawlReport:
    """Recorre el catalogo paginado desde start_url y genera urls.csv."""
    clock = now_fn or (lambda: datetime.now(timezone.utc))
    normalized_start = normalize_url(start_url)
    start_parts = urlsplit(normalized_start)
    allowed_scheme = start_parts.scheme
    allowed_netloc = start_parts.netloc

    owns_session = session is None
    http_session = session or requests.Session()
    report = CrawlReport()

    visited_pages: set[str] = set()
    pending_pages: deque[str] = deque([normalized_start])
    seen_book_urls: set[str] = set()
    manifest_rows: list[dict[str, str]] = []
    has_made_request = False

    try:
        while pending_pages:
            page_url = pending_pages.popleft()
            if page_url in visited_pages:
                continue
            if not is_in_scope(page_url, allowed_scheme, allowed_netloc, allow_category_page=False):
                continue

            visited_pages.add(page_url)
            response, error_entry, has_made_request = _fetch_with_retries(
                http_session,
                page_url,
                allowed_scheme=allowed_scheme,
                allowed_netloc=allowed_netloc,
                delay_seconds=delay_seconds,
                timeout_seconds=timeout_seconds,
                max_retries=max_retries,
                user_agent=user_agent,
                sleep_fn=sleep_fn,
                now_fn=clock,
                has_made_request=has_made_request,
            )
            if error_entry is not None or response is None:
                if error_entry is not None:
                    report.errors.append(error_entry)
                continue

            report.pages_visited += 1
            effective_page_url = normalize_url(getattr(response, "url", None) or page_url)
            visited_pages.add(effective_page_url)

            page_filename = f"page_{report.pages_visited:03d}.html"
            page_path = catalogue_dir / page_filename
            _atomic_write_bytes(page_path, response.content)
            report.catalogue_files.append(page_path.as_posix())

            book_urls, next_url = extract_catalogue_links(
                response.content,
                effective_page_url,
                allowed_scheme=allowed_scheme,
                allowed_netloc=allowed_netloc,
            )
            discovered_at = clock().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for book_url in book_urls:
                if book_url in seen_book_urls:
                    report.duplicates_discarded += 1
                    continue
                seen_book_urls.add(book_url)
                manifest_rows.append(
                    {
                        "doc_id": compute_doc_id(book_url),
                        "source_url": book_url,
                        "catalogue_url": effective_page_url,
                        "discovered_at": discovered_at,
                    }
                )

            if next_url and next_url not in visited_pages and next_url not in pending_pages:
                pending_pages.append(next_url)

        _atomic_write_urls_csv(output_urls_path, manifest_rows)
        report.urls_found = len(manifest_rows)
        return report
    finally:
        if owns_session:
            http_session.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crawler M1 para Books to Scrape")
    parser.add_argument("--start-url", default=DEFAULT_START_URL)
    parser.add_argument("--output-urls", type=Path, default=Path("data/raw/urls.csv"))
    parser.add_argument("--catalogue-dir", type=Path, default=Path("data/raw/catalogue"))
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--max-retries", type=int, default=3)
    args = parser.parse_args(argv)

    if args.delay < 1.0:
        parser.error("--delay debe ser >= 1.0 segundos para respetar la politica del sitio")

    report = crawl_catalogue(
        start_url=args.start_url,
        output_urls_path=args.output_urls,
        catalogue_dir=args.catalogue_dir,
        delay_seconds=args.delay,
        timeout_seconds=args.timeout,
        max_retries=args.max_retries,
    )
    print(
        f"pages_visited={report.pages_visited} urls_found={report.urls_found} "
        f"duplicates_discarded={report.duplicates_discarded} errors={len(report.errors)}"
    )
    if report.errors:
        for err in report.errors:
            print(f"ERROR: {err}")
    return 0 if not report.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
