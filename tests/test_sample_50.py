"""Pruebas para la seleccion reproducible de sample_50.csv (Issue #6)."""

import csv
from pathlib import Path

from scripts.build_sample_50 import SAMPLE_FIELDNAMES, select_stratified_sample


REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_CSV = REPO_ROOT / "data/gold_standard/sample_50.csv"
CRAWL_LOG = REPO_ROOT / "data/raw/crawl_log.csv"


def test_sample_50_file_integrity() -> None:
    assert SAMPLE_CSV.exists()
    with SAMPLE_CSV.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == SAMPLE_FIELDNAMES
        rows = list(reader)

    assert len(rows) == 50
    doc_ids = [r["doc_id"] for r in rows]
    assert len(set(doc_ids)) == 50
    assert doc_ids == sorted(doc_ids)

    assert sum(r["annotator"] == "@Riamu360" for r in rows) == 25
    assert sum(r["annotator"] == "@Jona4325" for r in rows) == 25
    assert all(r["annotator"] != r["reviewer"] for r in rows)

    # Ambas fichas sin descripcion del catalogo estan incluidas (una por anotador)
    assert "0ab736fe9d9666fe" in doc_ids[:25]
    assert "f8e15b2dd641a14e" in doc_ids[25:]

    with CRAWL_LOG.open(encoding="utf-8", newline="") as handle:
        valid_ids = {r["doc_id"] for r in csv.DictReader(handle) if r["status"] in {"ok", "skipped"}}
    assert set(doc_ids).issubset(valid_ids)
    assert all((REPO_ROOT / r["html_path"]).is_file() for r in rows)


def test_sample_selection_is_reproducible_with_same_seed(tmp_path: Path) -> None:
    records = []
    for idx in range(6):
        doc_id = f"{idx:016x}"
        html_rel = f"books/{doc_id}.html"
        target = tmp_path / html_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        desc_block = "" if idx == 2 else "<div id='product_description'></div><p>Texto</p>"
        cat = f"Cat{idx % 3}"
        target.write_text(
            f"<html><body><ul class='breadcrumb'><li>Home</li><li>Books</li><li><a>{cat}</a></li><li>T</li></ul>"
            f"{desc_block}</body></html>",
            encoding="utf-8",
        )
        records.append(
            {
                "doc_id": doc_id,
                "source_url": f"https://books.toscrape.com/catalogue/b_{idx}/index.html",
                "html_path": html_rel,
                "status": "ok",
            }
        )

    s1 = select_stratified_sample(records, root_dir=tmp_path, seed=42, sample_size=4)
    s2 = select_stratified_sample(list(reversed(records)), root_dir=tmp_path, seed=42, sample_size=4)
    assert s1 == s2
    assert len(s1) == 4
    assert f"{2:016x}" in {r["doc_id"] for r in s1}
