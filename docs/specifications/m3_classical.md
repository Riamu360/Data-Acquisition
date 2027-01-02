# Especificación — Módulo M3: Extractor Clásico mediante Selectores

- **Issue asociado:** [#8](https://github.com/Riamu360/Data-Acquisition/issues/8) (`B-10`)
- **Módulo objetivo:** `src/classical_scraper.py` (implementación en Issue `#9`)
- **Responsable (Desarrollador):** `@Riamu360` (Persona A)
- **Revisor:** `@Jona4325` (Persona B)

---

## 1. Propósito

Extraer de forma determinista los atributos estructurados de las fichas HTML locales adquiridas por M2 usando selectores CSS (`BeautifulSoup` / `lxml`), aplicando los selectores y supuestos documentados en [`docs/data_dictionary.md`](../data_dictionary.md), y generar el archivo `books_classical.csv` bajo un contrato único reutilizable por M4, M5 y M6.

---

## 2. Entradas, Salidas y Tipos de Datos

### Entradas
- **Registro de captura `data/raw/crawl_log.csv`:** emitido por M2. Se procesan únicamente las filas con `status` en `{"ok", "skipped"}`, ordenadas deterministamente por `doc_id`.
- **Archivos HTML locales (`html_path`):** resueltos de forma segura dentro de `root_dir` (`data/raw/books/<doc_id>.html`), leídos como bytes y decodificados explícitamente como **UTF-8**.
- **Reloj inyectable (`now_fn`):** para generar `scraped_at` reproducible en pruebas.

### Salidas
1. **Tabla principal `data/processed/books_classical.csv`** (`UTF-8`, separador `,`, una fila por documento válido procesado; nulos representados como campo vacío `""`, distinguiendo `0` de desconocido):

| Campo | Tipo | Nullable | Regla y significado |
|---|---|---|---|
| `doc_id` | `str` | No | Identificador de 16 hex del manifiesto/registro (asignado por código). |
| `book_id` | `str` | Sí | UPC mostrado en la tabla de la ficha; conservado como cadena para mantener ceros iniciales. |
| `title` | `str` | Sí | Título completo (`div.product_main h1`), espacios normalizados. |
| `category` | `str` | Sí | Categoría específica de las migas de pan (`ul.breadcrumb li:nth-last-child(2) a`). |
| `description` | `str` | Sí | Descripción literal (`#product_description ~ p`), espacios normalizados sin HTML residual ni resúmenes; vacío si falta. |
| `price` | `Decimal` (`str`) | Sí | Decimal no negativo con 2 decimales (precio con impuestos), sin símbolo monetario. |
| `currency` | `str` | Sí | Código ISO 4217 (`GBP` cuando el símbolo observado es `£`; vacío si es desconocido). |
| `rating` | `int` | Sí | Entero `1..5` convertido desde clase `One..Five`; vacío si falta o es desconocido. |
| `available_stock` | `int` | Sí | Entero `>= 0` extraído de `In stock (N available)`; vacío si no consta cantidad. |
| `number_of_reviews` | `int` | Sí | Entero `>= 0` desde la tabla (`Number of reviews`); `0` es valor válido distinto de vacío. |
| `image_url` | `str` | Sí | URL absoluta resuelta con `urljoin(source_url, src)` desde `div.item.active img`; sin descargar la imagen. |
| `source_url` | `str` | No | URL normalizada tomada de `crawl_log.csv` (asignada por código). |
| `scraped_at` | `str` | No | Marca temporal UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`, asignada por código). |

2. **Reporte de extracción `data/processed/classical_extraction_report.json`:**
   - `documents_processed: int`
   - `complete_records: int` y `partial_records: int`
   - `field_errors: list[dict[str, str]]` (`doc_id`, `field`, `error`)
   - `duplicate_upcs: dict[str, list[str]]` (UPC -> lista de `doc_id` que lo comparten, reportado para revisión humana sin eliminar filas)

---

## 3. Precondiciones, Restricciones y Manejo de Errores

- **Mismo contrato para M4:** los 13 campos, tipos, normalización y representación de nulos aplican de forma idéntica a `books_llm.csv` para garantizar comparabilidad directa en M5.
- **Sin suposiciones ni datos inventados:** si un selector no encuentra el elemento o el valor es inválido (por ejemplo símbolo monetario distinto de `£` o clase de estrellas desconocida), dejar el campo vacío `""` y registrar el detalle en `field_errors`.
- **Registros parciales preservados:** un fallo parcial en uno o más campos no descarta el documento; toda ficha válida de `crawl_log.csv` conserva exactamente una fila en `books_classical.csv`.
- **Unicidad de `doc_id` y trazabilidad de UPC:** si el `crawl_log.csv` contiene `doc_id` duplicados o `html_path` fuera de `root_dir`, detener antes de procesar. Si dos `doc_id` distintos comparten el mismo `book_id` (UPC), mantener ambas filas y reportar el UPC en `duplicate_upcs`.
- **Limpieza de texto:** normalizar espacios y saltos de línea (`" ".join(text.split())`), decodificar entidades HTML vía parser y asegurar ausencia de etiquetas HTML residuales sin truncar ni modificar contenido sustantivo de las descripciones.
- **Escritura atómica:** escribir el CSV y el reporte JSON mediante archivo temporal + `os.replace`.

---

## 4. Interfaces con Otros Módulos y Ejemplos I/O

- **Consume:** `data/raw/crawl_log.csv` y HTML locales `data/raw/books/<doc_id>.html` producidos por **M2 (`src/downloader.py`)**.
- **Entrega a:**
  - **M5 (`src/validation.py`):** `books_classical.csv` evaluado contra `gold_extraction.csv` en `sample_50.csv`.
  - **M6 (`src/corpus.py`):** columnas `doc_id`, `title`, `category` y `description` para construir el Corpus B.

### Ejemplo de salida (`books_classical.csv`)

```csv
doc_id,book_id,title,category,description,price,currency,rating,available_stock,number_of_reviews,image_url,source_url,scraped_at
8496bf8dba16cd78,a897fe39b1053632,A Light in the Attic,Poetry,"It's hard to imagine a world without A Light in the Attic...",51.77,GBP,3,22,0,https://books.toscrape.com/media/cache/fe/72/fe72f0532301ec28892ae79a629a293c.jpg,https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html,2027-01-02T15:40:00Z
```

---

## 5. Criterios de Aceptación y Casos de Prueba Previstos

### Criterios de aceptación
- [ ] Una fila en UTF-8 por cada ficha válida de `crawl_log.csv` (incluidos registros parciales), sin duplicados de `doc_id`.
- [ ] UPC (`book_id`) conservado como cadena exacta (sin pérdida de ceros iniciales ni conversión científica).
- [ ] Descripción ausente gestionada como campo vacío y sin HTML residual en descripciones presentes.
- [ ] URLs de portada resueltas de forma absoluta sin realizar descargas ni peticiones de red.
- [ ] Errores registrados por campo y duplicados de UPC reportados explícitamente sin borrarlos.

### Casos de prueba previstos (fixtures HTML locales, sin red)
1. **Precio con símbolo monetario y codificación UTF-8:** `£51.77` produce `price="51.77"` y `currency="GBP"`; moneda desconocida deja `currency=""` y registra error.
2. **Título largo y Unicode:** títulos con apóstrofes, comillas, guiones largos y tildes conservados íntegramente.
3. **Descripción ausente:** ficha sin `#product_description` produce `description=""` conservando el resto de campos.
4. **Valoración o stock no disponible:** ausencia o texto no numérico en stock/rating produce `""`, diferenciándolo de `0` en `number_of_reviews`.
5. **URL de portada relativa:** `../../media/cache/...` resuelta correctamente contra `source_url`.
6. **Cambios locales de estructura o clases:** alteración de una clase o etiqueta produce registro parcial y entrada en `field_errors`.
7. **Duplicados de UPC y protección de `doc_id`:** dos `doc_id` distintos con igual UPC se mantienen ambos y se reportan en `duplicate_upcs`.
