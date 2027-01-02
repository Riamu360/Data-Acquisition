"""Verifica localmente el manifiesto, el registro y los bytes de la captura."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

LOG_FIELDS = [
    "doc_id", "source_url", "final_url", "status", "http_status", "fetched_at",
    "elapsed_ms", "bytes", "html_path", "sha256", "error",
]


def verify(root: Path) -> dict:
    with (root / "data/raw/urls.csv").open(encoding="utf-8", newline="") as handle:
        manifest = list(csv.DictReader(handle))
    with (root / "data/raw/crawl_log.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != LOG_FIELDS:
            raise ValueError("Esquema de crawl_log.csv incorrecto")
        log = list(reader)
    expected = {row["doc_id"]: row["source_url"] for row in manifest}
    issues = []
    if len(expected) != len(manifest) or len(set(expected.values())) != len(manifest):
        issues.append("Manifiesto con identificadores o URLs duplicados")
    seen = set()
    valid = 0
    total_bytes = 0
    for row in log:
        doc_id = row["doc_id"]
        if not re.fullmatch(r"[0-9a-f]{16}", doc_id or "") or doc_id in seen:
            issues.append(f"Identificador inválido o repetido: {doc_id}")
            continue
        seen.add(doc_id)
        url = expected.get(doc_id)
        if url != row["source_url"] or hashlib.sha256((url or "").encode()).hexdigest()[:16] != doc_id:
            issues.append(f"URL o hash de identificador incorrecto: {doc_id}")
            continue
        if row["status"] not in {"ok", "skipped"}:
            issues.append(f"Descarga fallida: {doc_id}")
            continue
        relative = f"data/raw/books/{doc_id}.html"
        if row["html_path"] != relative:
            issues.append(f"Ruta incorrecta: {doc_id}")
            continue
        try:
            data = (root / relative).read_bytes()
        except OSError:
            issues.append(f"Archivo ausente o ilegible: {doc_id}")
            continue
        if (str(len(data)) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]
                or not re.search(br"<html(?:\s|>)", data[:8192], re.I) or row["error"]):
            issues.append(f"Contenido o registro inválido: {doc_id}")
            continue
        valid += 1
        total_bytes += len(data)
    if seen != set(expected):
        issues.append("El conjunto de identificadores del registro difiere del manifiesto")
    files = {p.name for p in (root / "data/raw/books").glob("*.html")}
    if files != {f"{doc_id}.html" for doc_id in expected}:
        issues.append("El conjunto de archivos HTML difiere del manifiesto")
    return {
        "verified_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "manifest_urls": len(manifest), "log_rows": len(log), "valid_html": valid,
        "coverage": valid / len(expected) if expected else 0,
        "valid_bytes": total_bytes, "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = verify(Path(__file__).resolve().parents[1])
    result = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    print(result, end="")
    if args.report:
        args.report.write_text(result, encoding="utf-8")
    return int(bool(report["issues"]) or report["coverage"] != 1)


if __name__ == "__main__":
    raise SystemExit(main())
