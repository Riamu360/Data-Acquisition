# Diccionario de datos de las fichas

- **Issue:** [#1](https://github.com/Riamu360/Data-Acquisition/issues/1)
- **Responsable:** @Jona4325
- **Fuente:** https://books.toscrape.com/

## Campos y selectores

Los selectores se aplican a la ficha individual. Para las filas de la tabla se selecciona `table.table-striped tr` y se compara el texto de `th` con la etiqueta indicada antes de leer `td`.

| Campo | Selector CSS o lectura | Tipo y transformación |
|---|---|---|
| `book_id` (UPC) | `table.table-striped tr`, etiqueta `UPC` | Cadena, conservar ceros iniciales. |
| `title` | `div.product_main h1` | Texto sin espacios exteriores. |
| `category` | `ul.breadcrumb li:nth-last-child(2) a` | Texto de la categoría en las migas de pan. |
| `description` | `#product_description ~ p` | Texto; si falta, dejar nulo. |
| `price` | `div.product_main p.price_color` | Decimal a partir del importe sin símbolo. |
| `currency` | Mismo nodo que `price` | El símbolo `£` observado se convierte en `GBP`. |
| `rating` | `div.product_main p.star-rating` | Clase `One` a `Five` convertida a entero 1–5. |
| `available_stock` | `div.product_main p.availability` | Extraer el entero de `In stock (N available)`. |
| `number_of_reviews` | `table.table-striped tr`, etiqueta `Number of reviews` | Entero no negativo. |
| `image_url` | `div.item.active img`, atributo `src` | Resolver con `urljoin(source_url, src)`; no descargar la imagen. |

## Supuestos y manejo de ausencias

- Leer los bytes HTML como UTF-8. El servidor observado declara `text/html` sin charset HTTP y el documento incluye UTF-8.
- Una descripción ausente queda nula. Una etiqueta de stock sin cantidad reconocible queda nula, salvo que se acuerde una regla explícita para ese estado. Cero reseñas es un valor válido.
- Una clase de estrellas desconocida queda nula. No inferir moneda para símbolos desconocidos.
- La categoría proviene de la penúltima miga de pan. Las tarjetas de catálogo no contienen todos los campos de la ficha.

## Evidencia HTTP y DOM

Se consultaron secuencialmente cinco fichas de categorías distintas con pausas de al menos un segundo. Cada respuesta fue HTTP 200 con `Content-Type: text/html`. Se compararon los textos, clases, atributo de imagen y filas de tabla extraídos con BeautifulSoup del HTML recibido y con los selectores del DOM de Chrome sobre ese mismo HTML. Las cinco comparaciones coincidieron. Se bloquearon recursos externos durante la comparación y no se descargaron imágenes.

| Categoría y ficha | UPC | Precio | Estrellas | Stock | Reseñas | Caracteres de descripción | HTTP / DOM |
|---|---|---:|---:|---:|---:|---:|---|
| [Travel · It's Only the Himalayas](https://books.toscrape.com/catalogue/its-only-the-himalayas_981/index.html) | `a22124811bfa8350` | £45.17 | 2 | 19 | 0 | 1405 | Coincide |
| [Mystery · Sharp Objects](https://books.toscrape.com/catalogue/sharp-objects_997/index.html) | `e00eb4fd7b871a48` | £47.82 | 4 | 20 | 0 | 1635 | Coincide |
| [Classics · The Secret Garden](https://books.toscrape.com/catalogue/the-secret-garden_413/index.html) | `abbb492978ff656d` | £15.08 | 4 | 5 | 0 | 962 | Coincide |
| [Science Fiction · Mesaerion: The Best Science Fiction Stories 1800-1849](https://books.toscrape.com/catalogue/mesaerion-the-best-science-fiction-stories-1800-1849_983/index.html) | `e30f54cea9b38190` | £37.59 | 1 | 19 | 0 | 1747 | Coincide |
| [Poetry · A Light in the Attic](https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html) | `a897fe39b1053632` | £51.77 | 3 | 22 | 0 | 1017 | Coincide |

## Fallo probable

Si el sitio inserta otra miga después de la categoría, `li:nth-last-child(2)` podría seleccionar un elemento diferente o ninguno. Una prueba con ese HTML modificado debe detectar la categoría ausente y evitar asignar silenciosamente un valor incorrecto.
