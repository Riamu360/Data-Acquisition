# Arquitectura del Sistema y Exploración Inicial

- **Issue asociado:** [#1](https://github.com/Riamu360/Data-Acquisition/issues/1) (`B-03`)
- **Sitio objetivo:** `https://books.toscrape.com/`
- **Responsable de este documento:** `@Riamu360` (Persona A)
- **Documento complementario (Persona B / `@Jona4325`):** `docs/data_dictionary.md` (inspección de >= 5 fichas de categorías distintas, selectores CSS/XPath por campo y ejemplo de fallo probable por cambio de estructura)

---

## 1. Evidencias de Exploración Inicial (`books.toscrape.com`)

Inspección realizada directamente por HTTP (`User-Agent: DataAcquisitionCourseBot/1.0`, pausa secuencial de `1.0 s` entre solicitudes):

### 1.1 Acceso y `robots.txt`
- `GET https://books.toscrape.com/robots.txt` → **`HTTP 404 Not Found`** (`Content-Type: text/html`, `nginx/1.21.6`, 153 bytes).
- Aunque el sitio no declara restricciones en `robots.txt`, el equipo adopta la siguiente **política obligatoria de solicitudes**:
  - Peticiones **estrictamente secuenciales** (sin concurrencia al host).
  - Pausa mínima de **`1.0 s`** entre peticiones (`REQUEST_DELAY_SECONDS=1.0`).
  - `timeout = 15 s`, reintentos acotados con backoff exponencial para fallos transitorios y respeto estricto de `Retry-After` ante códigos `429`/`503`.
  - **No descargar imágenes** (solo almacenar y resolver sus URLs absolutas).
  - Una sola captura local compartida en `data/raw/books/` para evitar descargas repetidas innecesarias.

### 1.2 Mecanismo de paginación y enlaces relativos
- **Portada (`https://books.toscrape.com/index.html`):**
  - `HTTP 200`, `51.294 bytes`, `20` tarjetas de libros (`<article class="product_pod">`).
  - Paginador observado:
    - `<li class="current"> Page 1 of 50 </li>`
    - `<li class="next"><a href="catalogue/page-2.html">next</a></li>`
  - Enlaces a fichas desde portada: relativos a la raíz, por ejemplo `catalogue/a-light-in-the-attic_1000/index.html` → resuelto con `urllib.parse.urljoin` a `https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html`.
- **Página intermedia (`https://books.toscrape.com/catalogue/page-2.html`):**
  - `HTTP 200`, `50.877 bytes`, `20` tarjetas de libros.
  - Paginador observado:
    - `<li class="previous"><a href="page-1.html">previous</a></li>`
    - `<li class="current"> Page 2 of 50 </li>`
    - `<li class="next"><a href="page-3.html">next</a></li>`
  - Enlaces a fichas desde `/catalogue/page-N.html`: relativos al directorio `/catalogue/`, por ejemplo `in-her-wake_980/index.html` (sin prefijo `catalogue/`) → resuelto con `urljoin` contra la URL de esa página de catálogo a `https://books.toscrape.com/catalogue/in-her-wake_980/index.html`.
- **Última página (`https://books.toscrape.com/catalogue/page-50.html`):**
  - `HTTP 200`, `20` tarjetas de libros.
  - Paginador observado: `<li class="previous"><a href="page-49.html">previous</a></li>` y `<li class="current"> Page 50 of 50 </li>`, **sin elemento `li.next`**. La ausencia de enlace `next` marca el fin natural del recorrido del catálogo (50 páginas x 20 = 1.000 fichas).

### 1.3 HTML recibido por HTTP vs DOM (independencia de JavaScript)
- La inspección del cuerpo HTML crudo recibido vía HTTP (`https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html`, `HTTP 200`, `9.279 bytes`) confirma que **todo el contenido requerido está presente en el HTML estático sin ejecutar JavaScript**:
  - Título (`<h1>A Light in the Attic</h1>`), migas de pan (`Home` → `Books` → `Poetry`), `UPC` (`a897fe39b1053632`), descripción (1.017 caracteres), disponibilidad (`In stock (22 available)`), reseñas (`0`) y ruta relativa de portada (`../../media/cache/fe/72/fe72f0532301ec28892ae79a629a293c.jpg` → `https://books.toscrape.com/media/cache/fe/72/fe72f0532301ec28892ae79a629a293c.jpg`).
  - Los scripts presentes (`jquery`, `bootstrap`, `oscar/ui.js`, `bootstrap-datetimepicker`) cumplen funciones visuales y de interfaz; no se requiere automatización de navegador (Playwright/Selenium).

### 1.4 Diferencias entre catálogo y ficha individual
- **Catálogo (`index.html`, `catalogue/page-*.html`):** solo muestra título (en tarjeta), miniatura de portada (`media/cache/...` o `../media/cache/...`), precio, estrellas de valoración y disponibilidad genérica (`In stock`). **No** incluye `UPC`, categoría específica, descripción, cantidad exacta en stock, número de reseñas ni la imagen de portada de la ficha.
- **Ficha individual (`catalogue/<slug>_<id>/index.html`):** contiene los 10 atributos objetivos requeridos para la extracción en M3/M4 y el gold standard.

### 1.5 Hallazgo de codificación HTTP (`ISO-8859-1` vs `UTF-8`)
- El servidor responde `Content-Type: text/html` **sin declarar `charset`**.
- Como resultado, la librería `requests` infiere por defecto `resp.encoding = "ISO-8859-1"`, aunque la etiqueta `<meta http-equiv="content-type" content="text/html; charset=UTF-8" />` y los bytes crudos (por ejemplo `b'\xc2\xa351.77'` para `£51.77`) son **UTF-8**.
- **Regla arquitectónica:**
  1. **M2 (Downloader)** debe persistir exactamente los bytes originales (`resp.content`) sin recodificarlos.
  2. **M3, M4 y M6** deben leer los HTML locales explícitamente como **UTF-8** (`encoding="utf-8"`) para evitar corrupción de caracteres (como `Â£`).

---

## 2. Arquitectura del Pipeline (M1–M8)

```text
books.toscrape.com
  │
  ▼ [M1: src/crawler.py — @Riamu360]
data/raw/catalogue/ + data/raw/urls.csv
  │
  ▼ [M2: src/downloader.py — @Jona4325]
data/raw/books/<doc_id>.html + data/raw/crawl_log.csv
  │
  ├──────────────────────────────────────────────┐
  ▼ [Selección fija: sample_50.csv]              ▼ [M3: src/classical_scraper.py — @Riamu360]
data/gold_standard/gold_extraction.csv         data/processed/books_classical.csv (1.000)
  │           │                                  │
  │           ▼ [M4: src/llm_scraper.py — @Jona4325]
  │         books_llm.csv + llm_evidence.jsonl + books_enriched.jsonl (50)
  │           │                                  │
  ▼           ▼                                  ▼
[M5: src/validation.py — @Riamu360]      [M6: src/corpus.py — @Jona4325]
Métricas de extracción y robustez        Corpus A, B (completos) + A50, B50, C50
                                                 │
                                                 ▼ [M7: src/retrieval.py — @Riamu360]
                                         Rankings BM25 y Dense Retrieval
                                                 │
                                                 ▼ [M8: src/evaluation.py — @Jona4325]
                                         queries.csv + qrels_50.csv -> P@5 y NDCG@10
```

---

## 3. Contratos de Interfaces Compartidas

Acordar estos esquemas desde la Iteración 0 permite trabajar M1/M2 y M3/M4 en paralelo usando fixtures en `tests/fixtures/`:

1. **Manifiesto `urls.csv` (salida de M1 → entrada de M2):**
   - Columnas: `doc_id,source_url,catalogue_url,discovered_at`
   - `doc_id`: identificador estable e independiente del extractor (por ejemplo, hash SHA-256 truncado a 16 hex de `source_url` normalizada).
2. **Registro de descarga `crawl_log.csv` (salida de M2 → entrada de M3/M4/M6):**
   - Columnas: `doc_id,source_url,final_url,status,http_status,fetched_at,elapsed_ms,bytes,html_path,sha256,error`
   - `html_path`: ruta relativa al repositorio (por ejemplo `data/raw/books/<doc_id>.html`).
3. **Contrato unificado de libros (`books_classical.csv` de M3 y `books_llm.csv` de M4):**
   - Codificación UTF-8, una fila por `doc_id` válido, nulos representados como campo vacío (distinguiendo `0` de desconocido):
   - Campos (13): `doc_id`, `book_id` (UPC como string), `title`, `category`, `description` (nullable), `price` (decimal >= 0), `currency` (ISO, ej. `GBP`), `rating` (1–5 nullable), `available_stock` (entero >= 0 nullable), `number_of_reviews` (entero >= 0), `image_url` (URL absoluta), `source_url`, `scraped_at` (UTC).
4. **Criterio de pruebas y CI:**
   - Ninguna prueba bajo `tests/` realiza peticiones masivas a Internet ni llamadas reales a APIs LLM; todo módulo se valida con fixtures HTML locales y respuestas simuladas.
