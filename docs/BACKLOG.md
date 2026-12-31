# Backlog del Proyecto (`05_web_scrapping`)

**Integrantes:**
- **Persona A (`@Riamu360`):** M1, M3, M5, M7 + revisión de M2, M4, M6, M8
- **Persona B (`@Jona4325`):** M2, M4, M6, M8 + revisión de M1, M3, M5, M7

**Dependencias:** `Iteración 0` → `M1` → `M2` → `Gold Standard + M3/M4` → `M5/M6` → `M7` → `M8` → `Cierre`

## Lista de tareas por iteración

| ID | Tarea | Responsable | Revisor | Rama sugerida | Estado |
|---|---|---|---|---|---|
| B-01 | Estructura base del repo, dependencias y `.gitignore` | `@Riamu360` | `@Jona4325` | `main` (setup inicial) | Hecho |
| B-02 | CI con `pytest`, plantilla de PR y protección de `main` | `@Riamu360` | `@Jona4325` | `main` (setup inicial) | Hecho |
| B-03 | Exploración inicial del sitio (`docs/architecture.md`, `docs/data_dictionary.md`) | `@Riamu360` + `@Jona4325` | Cruzada | `docs/site-exploration` | Pendiente |
| B-04 | Spec M1 (`docs/specifications/m1_crawler.md`) | `@Riamu360` | `@Jona4325` | `docs/spec-m1` | Pendiente |
| B-05 | M1. Crawler (`src/crawler.py`) + pruebas | `@Riamu360` | `@Jona4325` | `feature/m1-crawler` | Pendiente |
| B-06 | Spec M2 (`docs/specifications/m2_downloader.md`) | `@Jona4325` | `@Riamu360` | `docs/spec-m2` | Pendiente |
| B-07 | M2. Downloader (`src/downloader.py`) + captura local | `@Jona4325` | `@Riamu360` | `feature/m2-downloader` | Pendiente |
| B-08 | Selección reproducible de 50 fichas (`sample_50.csv`) | `@Riamu360` | `@Jona4325` | `data/sample-50` | Pendiente |
| B-09 | Gold standard de extracción (`gold_extraction.csv`: 25 A + 25 B) | `@Riamu360` + `@Jona4325` | Cruzada | `data/gold-standard` | Pendiente |
| B-10 | Spec M3 (`docs/specifications/m3_classical.md`) | `@Riamu360` | `@Jona4325` | `docs/spec-m3` | Pendiente |
| B-11 | M3. Extractor clásico (`src/classical_scraper.py`) + pruebas | `@Riamu360` | `@Jona4325` | `feature/m3-classical` | Pendiente |
| B-12 | Spec M4 (`docs/specifications/m4_llm.md`) | `@Jona4325` | `@Riamu360` | `docs/spec-m4` | Pendiente |
| B-13 | M4. Extractor LLM + enriquecimiento (`src/llm_scraper.py`) | `@Jona4325` | `@Riamu360` | `feature/m4-llm` | Pendiente |
| B-14 | Spec M5 (`docs/specifications/m5_validation.md`) | `@Riamu360` | `@Jona4325` | `docs/spec-m5` | Pendiente |
| B-15 | M5. Validación y robustez en 10 variantes HTML (`src/validation.py`) | `@Riamu360` | `@Jona4325` | `feature/m5-validation` | Pendiente |
| B-16 | Spec M6 (`docs/specifications/m6_corpus.md`) | `@Jona4325` | `@Riamu360` | `docs/spec-m6` | Pendiente |
| B-17 | M6. Construcción de Corpus A, B, C y A50/B50/C50 (`src/corpus.py`) | `@Jona4325` | `@Riamu360` | `feature/m6-corpus` | Pendiente |
| B-18 | Spec M7 (`docs/specifications/m7_retrieval.md`) | `@Riamu360` | `@Jona4325` | `docs/spec-m7` | Pendiente |
| B-19 | M7. Motor de búsqueda BM25 + Dense Retrieval (`src/retrieval.py`) | `@Riamu360` | `@Jona4325` | `feature/m7-retrieval` | Pendiente |
| B-20 | Spec M8 y consultas (`queries.csv`) | `@Jona4325` *(con `@Riamu360`)* | `@Riamu360` | `docs/spec-m8` | Pendiente |
| B-21 | Qrels manuales (`qrels_50.csv`, 50 libros x >=5 consultas) | `@Riamu360` + `@Jona4325` | Cruzada | `data/qrels-50` | Pendiente |
| B-22 | M8. Evaluación RI Precision@5 y NDCG@10 (`src/evaluation.py`) | `@Jona4325` | `@Riamu360` | `feature/m8-evaluation` | Pendiente |
| B-23 | Prueba de integración end-to-end (manifiesto a ranking) | `@Riamu360` | `@Jona4325` | `test/e2e-pipeline` | Pendiente |
| B-24 | Notebook de resultados y conclusiones (`notebooks/experiments.ipynb`) | `@Riamu360` + `@Jona4325` | Cruzada | `feature/experiments-notebook` | Pendiente |
| B-25 | Cierre de `docs/review_log.md` y tag final en `main` | `@Jona4325` | `@Riamu360` | `docs/final-release` | Pendiente |
