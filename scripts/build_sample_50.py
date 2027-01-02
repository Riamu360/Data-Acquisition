"""Genera de forma reproducible la muestra fija de 50 libros (Issue #6)."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import random
from lxml import html as lxml_html

SAMPLE_SIZE = 50
DEFAULT_SEED = 42
SAMPLE_FIELDNAMES = ["doc_id", "source_url", "html_path", "annotator", "reviewer"]


def inspect_record(html_bytes: bytes) -> tuple[str, bool]:
    """Devuelve (categoria, tiene_descripcion_ausente) desde el HTML local."""
    doc = lxml_html.fromstring(html_bytes.decode("utf-8", errors="replace"))
    bc = doc.xpath("//ul[contains(@class,'breadcrumb')]/li[last()-1]/a/text()")
    category = bc[0].strip() if bc else ""
    desc = doc.xpath("//*[@id='product_description']/following-sibling::p[1]/text()")
    missing_desc = not desc or not desc[0].strip()
    return category, missing_desc


def select_stratified_sample(
    records: list[dict[str, str]],
    *,
    root_dir: Path,
    seed: int = DEFAULT_SEED,
    sample_size: int = SAMPLE_SIZE,
) -> list[dict[str, str]]:
    """Selecciona 50 fichas ordenadas por doc_id garantizando categorias variadas y ausencias."""
    valid_sorted = sorted(
        (r for r in records if r.get("status") in {"ok", "skipped"}),
        key=lambda r: r["doc_id"],
    )
    by_category: dict[str, list[tuple[dict[str, str], bool]]] = {}
    for row in valid_sorted:
        html_bytes = (root_dir / row["html_path"]).read_bytes()
        category, missing_desc = inspect_record(html_bytes)
        by_category.setdefault(category, []).append((row, missing_desc))

    rng = random.Random(seed)
    selected_rows: list[dict[str, str]] = []
    selected_ids: set[str] = set()

    # 1. Tomar 1 libro por cada categoria (priorizando fichas con campo ausente en su estrato)
    categories = sorted(by_category)
    for cat in categories:
        if len(selected_rows) >= sample_size:
            break
        candidates = by_category[cat]
        missing_candidates = [item[0] for item in candidates if item[1]]
        if missing_candidates:
            pick = rng.choice(missing_candidates)
        else:
            pick = rng.choice([item[0] for item in candidates])
        selected_rows.append(pick)
        selected_ids.add(pick["doc_id"])

    # 2. Si hubiera menos de 50 categorias, completar aleatoriamente sobre el resto ordenado
    if len(selected_rows) < sample_size:
        remaining = [r for r in valid_sorted if r["doc_id"] not in selected_ids]
        extra = rng.sample(remaining, sample_size - len(selected_rows))
        selected_rows.extend(extra)

    selected_rows.sort(key=lambda r: r["doc_id"])
    half = sample_size // 2
    output: list[dict[str, str]] = []
    for idx, row in enumerate(selected_rows):
        annotator = "@Riamu360" if idx < half else "@Jona4325"
        reviewer = "@Jona4325" if idx < half else "@Riamu360"
        output.append(
            {
                "doc_id": row["doc_id"],
                "source_url": row["source_url"],
                "html_path": row["html_path"],
                "annotator": annotator,
                "reviewer": reviewer,
            }
        )
    return output


def build_sample(
    log_path: Path = Path("data/raw/crawl_log.csv"),
    output_path: Path = Path("data/gold_standard/sample_50.csv"),
    *,
    root_dir: Path = Path("."),
    seed: int = DEFAULT_SEED,
) -> list[dict[str, str]]:
    """Lee crawl_log.csv, genera sample_50.csv y lo devuelve."""
    root = root_dir.resolve()
    with (root / log_path).open(encoding="utf-8", newline="") as handle:
        records = list(csv.DictReader(handle))
    sample = select_stratified_sample(records, root_dir=root, seed=seed)
    out = root / output_path
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SAMPLE_FIELDNAMES)
        writer.writeheader()
        writer.writerows(sample)
    return sample


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera sample_50.csv reproducible")
    parser.add_argument("--log", type=Path, default=Path("data/raw/crawl_log.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/gold_standard/sample_50.csv"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    sample = build_sample(args.log, args.output, seed=args.seed)
    print(f"selected={len(sample)} seed={args.seed} output={args.output.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
