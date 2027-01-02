"""Verificación independiente del contrato de M1 con el fixture compartido."""

import csv
import hashlib
from pathlib import Path
from urllib.parse import urldefrag, urljoin


FIXTURE = Path(__file__).parent / "fixtures" / "urls_sample.csv"


def test_fixture_ids_and_fragment_stability():
    with FIXTURE.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    for row in rows:
        url = row["source_url"]
        normalized, _ = urldefrag(url + "#reviews")
        expected = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        assert row["doc_id"] == expected


def test_relative_link_on_catalogue_page():
    assert urljoin(
        "https://books.toscrape.com/catalogue/page-2.html",
        "in-her-wake_980/index.html#reviews",
    ).split("#")[0] == "https://books.toscrape.com/catalogue/in-her-wake_980/index.html"
