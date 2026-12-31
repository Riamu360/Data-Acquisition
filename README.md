# Data Acquisition — 05 Web Scraping y Recuperación de Información

Proyecto en parejas para adquirir hasta 1.000 fichas de [Books to Scrape](https://books.toscrape.com/), comparar extracción clásica determinista frente a extracción con LLM sobre una muestra de 50 libros, y evaluar su impacto en Recuperación de Información (BM25 y Dense Retrieval).

## Equipo y roles

| Integrante | Rol | Módulos que desarrolla | Módulos que revisa |
|---|---|---|---|
| `@Riamu360` | **Persona A** | M1 Crawler, M3 Extractor clásico, M5 Validación y robustez, M7 Motor de búsqueda | M2, M4, M6, M8 |
| `@Jona4325` | **Persona B** | M2 Downloader, M4 Extractor LLM, M6 Construcción del corpus, M8 Evaluación RI | M1, M3, M5, M7 |

Las tareas transversales (exploración inicial, anotación del *gold standard* de 50 fichas 25/25, juicios de relevancia `qrels_50.csv` y `notebooks/experiments.ipynb`) se realizan de forma conjunta y con validación cruzada. Ver el detalle completo en [`docs/BACKLOG.md`](docs/BACKLOG.md).

## Reglas de GitHub Flow (`main` en producción)

1. **`main` siempre en producción:** no se realizan commits directos a `main`; todo cambio funcional entra verificado y con pruebas en verde.
2. **Issue primero:** cada módulo y tarea parte de un Issue en GitHub y su especificación previa en `docs/specifications/`.
3. **Ramas cortas:** crear ramas desde `main` actualizado (`docs/...`, `feature/m1-crawler`, etc.).
4. **Aprobación cruzada obligatoria:** todo Pull Request debe vincular un Issue, pasar CI (`pytest`) y ser revisado/aprobado por el compañero con pruebas independientes. Sin autoaprobaciones.

## Instalación y pruebas

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
# Para M4 (LLM API), M7 (Dense Retrieval) y notebooks:
pip install -r requirements-ml.txt

cp .env.example .env
pytest -v
```

## Estructura del proyecto

```text
Data-Acquisition/
├── README.md
├── requirements.txt
├── requirements-ml.txt
├── .gitignore
├── .env.example
├── docs/
│   ├── BACKLOG.md
│   ├── review_log.md
│   └── specifications/
│       └── _template.md
├── src/
├── tests/
│   ├── fixtures/
│   └── test_smoke.py
├── data/
│   ├── raw/
│   ├── processed/
│   └── gold_standard/
├── notebooks/
└── .github/
    ├── workflows/ci.yml
    └── pull_request_template.md
```
