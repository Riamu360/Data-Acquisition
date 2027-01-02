# Especificación — Módulo M1: Descubrimiento de URLs (Crawler)

- **Issue asociado:** [#2](https://github.com/Riamu360/Data-Acquisition/issues/2) (`B-04`)
- **Módulo objetivo:** `src/crawler.py` (implementación en Issue `#3`)
- **Responsable (Desarrollador):** `@Riamu360` (Persona A)
- **Revisor:** `@Jona4325` (Persona B)

---

## 1. Propósito

Recorrer de forma controlada y secuencial la paginación del catálogo de `https://books.toscrape.com/` partiendo únicamente desde la URL principal, descubrir las URLs únicas de todas las fichas individuales de libros (sin generar URLs artificialmente por rangos numéricos), guardar las páginas HTML del catálogo y emitir el manifiesto `urls.csv` junto con el resumen de recorrido.

---

## 2. Entradas, Salidas y Tipos de Datos

### Entradas
- `start_url: str = "https://books.toscrape.com/index.html"` (URL inicial del catálogo).
- `output_urls_path: Path = Path("data/raw/urls.csv")`
- `catalogue_dir: Path = Path("data/raw/catalogue")`
- `delay_seconds: float = 1.0` (pausa mínima entre solicitudes HTTP reales al host; debe ser `>= 1.0` en producción).
- `timeout_seconds: float = 15.0`
- `max_retries: int = 3`
- `session: requests.Session | None = None` (inyectable para pruebas unitarias con mocks/fixtures sin red).

### Salidas
1. **Manifiesto `data/raw/urls.csv`** (codificación `UTF-8`, separador `,`, una fila por ficha única descubierta, ordenado deterministamente por `doc_id` o orden de descubrimiento estable):

| Campo | Tipo | Obligatorio | Descripción y formato |
|---|---|---|---|
| `doc_id` | `str` | Sí | Primeros 16 caracteres hexadecimales en minúsculas de `SHA-256(source_url_normalizada.encode("utf-8"))`. Estable e independiente del extractor. |
| `source_url` | `str` | Sí | URL absoluta normalizada de la ficha individual del libro. |
| `catalogue_url` | `str` | Sí | URL absoluta normalizada de la página de catálogo donde se descubrió por primera vez la ficha. |
| `discovered_at` | `str` | Sí | Marca temporal UTC en formato ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`). |

2. **Páginas del catálogo en `data/raw/catalogue/`:**
   - Bytes HTTP originales (`resp.content`) guardados por página recorrida (ej. `page_001.html`, `page_002.html`, ...) para trazabilidad sin alterar la codificación UTF-8 original.

3. **Resumen de ejecución (`CrawlReport`):**
   - `pages_visited: int`
   - `urls_found: int` (URLs únicas válidas en `urls.csv`)
   - `duplicates_discarded: int`
   - `errors: list[dict[str, str | int | None]]` (URL, código HTTP si aplica y detalle del error)

---

## 3. Precondiciones, Restricciones y Manejo de Errores

- **Alcance estricto (scope):**
  - Solo se navega dentro del mismo esquema (`https`) y host (`books.toscrape.com`).
  - Solo se encolan enlaces de paginación del catálogo (`li.next > a`) y se extraen enlaces a fichas de libros desde `<article class="product_pod">`.
  - Se ignoran y descartan enlaces externos, rutas a imágenes/medios (`/media/`), archivos estáticos y páginas de categorías laterales redundantes.
- **Prevención de ciclos y duplicados:**
  - Se mantienen un conjunto `visited_pages: set[str]` de URLs de catálogo ya visitadas y una cola FIFO `pending_pages: deque[str]`.
  - Se mantiene un conjunto `seen_book_urls: set[str]` para descartar fichas duplicadas incrementando `duplicates_discarded`.
- **Resolución relativa y normalización:**
  - Toda URL relativa se resuelve contra la URL efectiva de la página actual mediante `urllib.parse.urljoin(current_page_url, href)` (por ejemplo, en `index.html` se resuelve `catalogue/a-light-in-the-attic_1000/index.html`, mientras que en `catalogue/page-2.html` se resuelve `in-her-wake_980/index.html`).
  - La normalización pasa esquema y host a minúsculas, elimina el fragmento (`#...`), resuelve segmentos `.` / `..` y preserva parámetros de query significativos sin alterar su contenido.
- **Errores HTTP y red:**
  - Peticiones secuenciales con pausa `>= 1.0 s` y `timeout = 15 s`.
  - Para errores transitorios (`429`, `500`, `502`, `503`, `504` o fallos de conexión/timeout), aplicar hasta `max_retries` reintentos con espera exponencial, respetando la cabecera `Retry-After` cuando esté presente.
  - Para errores definitivos (`404` u otros `4xx`, o tras agotar reintentos), registrar el error en `CrawlReport.errors` y continuar/finalizar limpiamente sin escribir URLs inválidas en `urls.csv`.
  - Si el total de fichas únicas difiere de 1.000, el reporte final debe documentar la causa observada.

---

## 4. Interfaces con Otros Módulos y Ejemplos I/O

- **Módulo consumidor:** **M2 (`src/downloader.py`)** lee `data/raw/urls.csv`, usa `doc_id` como nombre/clave del archivo HTML (`data/raw/books/<doc_id>.html`) y `source_url` para descargar los bytes originales.
- **Fixture contractual disponible:** [`tests/fixtures/urls_sample.csv`](../../tests/fixtures/urls_sample.csv) (permite a `@Jona4325` diseñar y probar M2 en paralelo antes de la captura completa).

### Ejemplo de entrada/salida

**Entrada (extracto HTML en `https://books.toscrape.com/catalogue/page-2.html`):**
```html
<article class="product_pod">
  <h3><a href="in-her-wake_980/index.html" title="In Her Wake">In Her Wake</a></h3>
</article>
<ul class="pager">
  <li class="next"><a href="page-3.html">next</a></li>
</ul>
```

**Salida en `urls.csv`:**
```csv
doc_id,source_url,catalogue_url,discovered_at
b8d6b4a9b3a448f1,https://books.toscrape.com/catalogue/in-her-wake_980/index.html,https://books.toscrape.com/catalogue/page-2.html,2026-12-31T00:00:00Z
```

---

## 5. Criterios de Aceptación y Casos de Prueba Previstos

### Criterios de aceptación
- [ ] Recorre el catálogo completo siguiendo `li.next > a` desde la página principal hasta la página final sin enlace siguiente.
- [ ] No construye URLs de libros ni páginas de forma artificial por rango numérico.
- [ ] Genera `urls.csv` en UTF-8 con `doc_id` determinista (16 hex de SHA-256) y sin duplicados de `doc_id` ni `source_url`.
- [ ] Guarda los HTML del catálogo sin recodificar los bytes originales.
- [ ] Finaliza garantizado ante ciclos y descarta enlaces fuera de dominio o de categorías innecesarias.
- [ ] Reporta `pages_visited`, `urls_found`, `duplicates_discarded` y `errors`.

### Casos de prueba previstos (mocks/fixtures locales, sin red real)
1. **Paginación con enlaces relativos:** recorrido desde raíz (`catalogue/page-2.html`) hacia subpágina (`/catalogue/page-3.html`) resolviendo rutas relativas distintas.
2. **Página final sin enlace siguiente:** el crawler se detiene limpiamente al no encontrar `li.next > a`.
3. **Enlace de libro duplicado:** un libro repetido en la misma página o entre páginas incrementa `duplicates_discarded` y aparece una sola vez en `urls.csv`.
4. **Ciclo en paginación:** `page-2.html` apunta de vuelta a `index.html` o a sí misma; `visited_pages` evita bucle infinito.
5. **Enlace externo / fuera de alcance:** un enlace a otro dominio o a una imagen/categoría lateral es ignorado.
6. **Respuesta HTTP fallida:** error `404` / `500` / timeout registrado en `errors` sin corromper `urls.csv`.
7. **Estabilidad de `doc_id`:** la misma URL con `#section` produce exactamente el mismo `doc_id`.
