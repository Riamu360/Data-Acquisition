"""M2: descarga secuencial y reanudable de fichas HTML."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import os
from pathlib import Path
import re
import tempfile
import time
from typing import Callable
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit

import requests

INPUT_FIELDS = ["doc_id", "source_url", "catalogue_url", "discovered_at"]
LOG_FIELDS = [
    "doc_id", "source_url", "final_url", "status", "http_status", "fetched_at",
    "elapsed_ms", "bytes", "html_path", "sha256", "error",
]
RETRY_CODES = {429, 500, 502, 503, 504}
HOST = "books.toscrape.com"
USER_AGENT = "DataAcquisitionCourseBot/1.0"


def _normalize(url: str) -> str:
    parts = urlsplit(urldefrag(url.strip())[0])
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, ""))


def _allowed(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and parts.netloc == HOST
    except ValueError:
        return False


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _html(data: bytes, content_type: str = "") -> bool:
    mime = content_type.split(";", 1)[0].strip().lower()
    return (not mime or mime in {"text/html", "application/xhtml+xml"}) and bool(
        re.search(br"<html(?:\s|>)", data[:8192], re.I)
    )


def _retry_after(value: str, now: datetime) -> float:
    try:
        return max(0.0, float(value))
    except (ValueError, TypeError):
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(0.0, (date - now).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return 0.0


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(data)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def _read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != INPUT_FIELDS:
            raise ValueError("Encabezado de urls.csv inválido")
        rows = list(reader)
    seen = set()
    for row in rows:
        if None in row or any(not row.get(field) for field in INPUT_FIELDS):
            raise ValueError("Fila incompleta en urls.csv")
        url = _normalize(row["source_url"])
        doc_id = row["doc_id"]
        if not _allowed(url) or not re.fullmatch(r"[0-9a-f]{16}", doc_id):
            raise ValueError("URL o doc_id fuera del contrato")
        if _hash(url.encode("utf-8"))[:16] != doc_id or doc_id in seen:
            raise ValueError("doc_id duplicado o incompatible con source_url")
        row["source_url"] = url
        seen.add(doc_id)
    return rows


def _previous_log(path: Path) -> dict[str, dict[str, str]]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != LOG_FIELDS:
                return {}
            return {row["doc_id"]: row for row in reader if row.get("status") in {"ok", "skipped"}}
    except (OSError, UnicodeError, csv.Error):
        return {}


def download_books(
    manifest_path: Path = Path("data/raw/urls.csv"),
    books_dir: Path = Path("data/raw/books"),
    log_path: Path = Path("data/raw/crawl_log.csv"),
    *,
    root_dir: Path = Path("."),
    session=None,
    delay_seconds: float = 1.0,
    timeout_seconds: float = 15.0,
    max_retries: int = 3,
    sleep_fn: Callable[[float], None] = time.sleep,
    now_fn: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> list[dict]:
    if delay_seconds < 1 or timeout_seconds <= 0 or max_retries < 0:
        raise ValueError("Pausa, timeout o reintentos inválidos")
    root = root_dir.resolve()
    manifest_path = (root / manifest_path).resolve()
    books_dir = (root / books_dir).resolve()
    log_path = (root / log_path).resolve()
    books_dir.relative_to(root)
    log_path.relative_to(root)
    rows = _read_manifest(manifest_path)
    previous = _previous_log(log_path)
    owns_session = session is None
    http = session if session is not None else requests.Session()
    sent = False
    wait = delay_seconds
    results = []
    try:
        for item in rows:
            doc_id, source = item["doc_id"], item["source_url"]
            target = books_dir / f"{doc_id}.html"
            relative = target.relative_to(root).as_posix()
            record = dict.fromkeys(LOG_FIELDS, "")
            record.update(doc_id=doc_id, source_url=source, status="error", elapsed_ms=0)
            old = previous.get(doc_id, {})
            if old.get("source_url") == source and old.get("html_path") == relative:
                try:
                    payload = target.read_bytes()
                    if _html(payload) and old.get("sha256") == _hash(payload) and old.get("bytes") == str(len(payload)) and old.get("fetched_at"):
                        record.update(status="skipped", final_url=old.get("final_url", source),
                                      http_status=old.get("http_status", ""), fetched_at=old["fetched_at"],
                                      bytes=len(payload), html_path=relative, sha256=_hash(payload))
                        results.append(record)
                        continue
                except OSError:
                    pass
            started = monotonic_fn()
            url = source
            visited = {url}
            redirects = 0
            attempt = 0
            while True:
                if sent:
                    sleep_fn(wait)
                sent = True
                wait = delay_seconds
                try:
                    response = http.get(url, headers={"User-Agent": USER_AGENT},
                                        timeout=timeout_seconds, allow_redirects=False)
                except requests.RequestException as exc:
                    record["error"] = type(exc).__name__
                    if attempt < max_retries:
                        wait = max(delay_seconds, 2.0 ** attempt)
                        attempt += 1
                        continue
                    break
                record.update(final_url=url, http_status=response.status_code)
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("Location", "")
                    try:
                        dest = _normalize(urljoin(url, location)) if location else ""
                    except ValueError:
                        dest = ""
                    if not dest or not _allowed(dest) or dest in visited or redirects >= 5:
                        record["error"] = "Redirección inválida, externa o cíclica"
                        break
                    visited.add(dest)
                    redirects += 1
                    url = dest
                    continue
                if response.status_code in RETRY_CODES:
                    wait = max(delay_seconds, 2.0 ** attempt,
                               _retry_after(response.headers.get("Retry-After", ""), now_fn()))
                    if attempt < max_retries:
                        attempt += 1
                        continue
                if response.status_code != 200:
                    record["error"] = f"HTTP {response.status_code}"
                    break
                payload = response.content
                if not _html(payload, response.headers.get("Content-Type", "")):
                    record["error"] = "Respuesta no HTML"
                    break
                try:
                    _atomic_write(target, payload)
                except OSError as exc:
                    record["error"] = f"Error de escritura: {type(exc).__name__}"
                    break
                record.update(status="ok", fetched_at=now_fn().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                              bytes=len(payload), html_path=relative, sha256=_hash(payload), error="")
                break
            record["elapsed_ms"] = max(0, round((monotonic_fn() - started) * 1000))
            results.append(record)
    finally:
        if owns_session:
            http.close()
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=LOG_FIELDS)
    writer.writeheader()
    writer.writerows(results)
    _atomic_write(log_path, buffer.getvalue().encode("utf-8"))
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Descargador M2 de fichas")
    parser.add_argument("--manifest", type=Path, default=Path("data/raw/urls.csv"))
    parser.add_argument("--books-dir", type=Path, default=Path("data/raw/books"))
    parser.add_argument("--log", type=Path, default=Path("data/raw/crawl_log.csv"))
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args(argv)
    try:
        rows = download_books(args.manifest, args.books_dir, args.log, delay_seconds=args.delay)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error de ejecución: {exc}")
        return 1
    print(" ".join(f"{status}={sum(row['status'] == status for row in rows)}"
                   for status in ("ok", "skipped", "error")))
    return int(any(row["status"] == "error" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
