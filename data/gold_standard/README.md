# Protocolo de Muestra Fija y Gold Standard (Iteración 2)

- **Issues asociados:** [#6](https://github.com/Riamu360/Data-Acquisition/issues/6) (`B-08`) y [#7](https://github.com/Riamu360/Data-Acquisition/issues/7) (`B-09`)
- **Archivo congelado de muestra:** `data/gold_standard/sample_50.csv`

## 1. Procedimiento de selección estratificada reproducible

1. Se parte de las 1.000 fichas válidas de `data/raw/crawl_log.csv` (`status` en `ok` o `skipped`), ordenadas estrictamente de menor a mayor por `doc_id`.
2. Se agrupa por la categoría de cada ficha (`50` categorías distintas en el catálogo completo).
3. Con semilla fija `seed = 42` (`scripts/build_sample_50.py`), se selecciona exactamente **1 ficha por categoría** (50 en total):
   - En los estratos que contienen fichas con `description` ausente (`Default` -> `0ab736fe9d9666fe` y `Classics` -> `f8e15b2dd641a14e`, únicos dos libros sin descripción en todo el catálogo), se prioriza esa ficha para garantizar cobertura de campos nulos.
   - En las otras 48 categorías se toma una ficha con `random.Random(42)`.
4. La muestra final de 50 libros se ordena por `doc_id` y se reparte equitativamente para anotación cruzada manual (sin incluir atributos extraídos en `sample_50.csv` para no sesgar la anotación):
   - **Filas 1–25:** anota `@Riamu360`, verifica `@Jona4325` (incluye `0ab736fe9d9666fe`).
   - **Filas 26–50:** anota `@Jona4325`, verifica `@Riamu360` (incluye `f8e15b2dd641a14e`).

## 2. Reglas de anotación y normalización para `gold_extraction.csv` (acuerdo previo a M4)

- **Fuente de verdad:** observar directamente cada archivo HTML en `data/raw/books/<doc_id>.html` (prohibido copiar salidas de Beautiful Soup o LLM).
- **Campos manuales (10):** `book_id` (UPC como string con ceros iniciales), `title`, `category`, `description` (texto literal completo sin resúmenes ni HTML residual; vacío si falta), `price` (decimal con punto y 2 decimales), `currency` (`GBP` para `£`), `rating` (entero `1..5`), `available_stock` (entero `>= 0`), `number_of_reviews` (entero `>= 0`), `image_url` (URL absoluta resuelta contra `source_url`).
- **Normalización idéntica para M3, M4 y M5:** colapsar saltos/espacios múltiples (`" ".join(s.split())`), leer UTF-8 literal, distinguir `0` de campo vacío/nulo.
- **Congelación:** resolver desacuerdos y congelar `data/gold_standard/gold_extraction.csv` antes de ajustar prompts finales o medir resultados de M3/M4.
