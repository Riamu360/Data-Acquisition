# Especificación — Módulo M2: Descarga de fichas

- **Issue asociado:** [#4](https://github.com/Riamu360/Data-Acquisition/issues/4)
- **Responsable (Desarrollador):** @Jona4325
- **Revisor:** @Riamu360
- **Módulo objetivo:** `src/downloader.py`, implementación en el Issue #5.

## 1. Propósito

Descargar las fichas individuales descubiertas por M1 y conservar sus bytes HTML originales. M2 entrega una captura local trazable para M3, M4 y M6. No descarga imágenes ni otros recursos de la página.

## 2. Entradas, salidas y tipos de datos

### Entradas

- Manifiesto UTF-8 `data/raw/urls.csv` con columnas `doc_id,source_url,catalogue_url,discovered_at`, según [M1](m1_crawler.md). El fixture contractual es [urls_sample.csv](../../tests/fixtures/urls_sample.csv).
- Directorio de salida `data/raw/books/` y registro `data/raw/crawl_log.csv`. Las rutas serán configurables para pruebas.
- Sesión HTTP inyectable, pausa mínima de 1 segundo, `timeout_seconds=15` y `max_retries=3` reintentos adicionales a la solicitud inicial. El reloj y la espera serán sustituibles en pruebas.

### Archivos de salida

Cada ficha válida se guarda en `data/raw/books/<doc_id>.html` con los bytes de `response.content` sin recodificación. Escribir primero un archivo temporal en el mismo directorio y reemplazar el destino al completar la escritura. El contenido se valida como HTML antes de guardarlo.

El registro UTF-8, separado por comas, contiene una fila por documento procesado en esta secuencia exacta.

| Columna | Tipo y significado |
|---|---|
| `doc_id` | Cadena de 16 hexadecimales de M1. |
| `source_url` | URL normalizada del manifiesto. |
| `final_url` | URL efectiva tras redirecciones permitidas; vacía si no hubo respuesta. |
| `status` | `ok`, `skipped` o `error`. |
| `http_status` | Código HTTP entero de la última respuesta, vacío si no hubo respuesta. |
| `fetched_at` | Instante UTC ISO 8601 (`YYYY-MM-DDTHH:MM:SSZ`) de la descarga exitosa. Al reanudar se conserva el anterior; vacío en errores sin descarga válida. |
| `elapsed_ms` | Duración de la operación en milisegundos, incluidas las esperas; 0 para `skipped`. |
| `bytes` | Tamaño del HTML válido en bytes, incluido `skipped`; vacío en error. |
| `html_path` | Ruta relativa al repositorio con separadores `/`; vacía en error. |
| `sha256` | SHA-256 hexadecimal en minúsculas de los bytes guardados; vacío en error. |
| `error` | Detalle breve sin secretos en caso de error; vacío en `ok` y `skipped`. |

Los nulos se escriben como campos vacíos. El registro se escribe de forma atómica al finalizar. Tras una interrupción, los archivos sin una entrada válida en el registro se consideran pendientes de descarga.

## 3. Precondiciones, restricciones y manejo de errores

- Validar el encabezado del manifiesto antes de acceder a la red. Exigir `doc_id` válido y coincidente con los primeros 16 hexadecimales de SHA-256 de `source_url` normalizada. Rechazar identificadores duplicados y URLs fuera de `https://books.toscrape.com/` para impedir rutas inseguras y descargas fuera del alcance.
- Procesar filas secuencialmente. Mantener al menos un segundo entre solicitudes reales al host, incluidas redirecciones y reintentos. Usar el agente de usuario `DataAcquisitionCourseBot/1.0`. No solicitar recursos enlazados.
- Permitir hasta cinco redirecciones dentro del mismo esquema y host. Validar cada destino antes de solicitarlo. Registrar un error si hay un ciclo o un destino fuera del alcance.
- Reintentar errores de conexión, timeout y HTTP 429, 500, 502, 503 y 504 hasta tres veces. Esperar 1, 2 y 4 segundos como mínimo. Si `Retry-After` indica una espera mayor, respetarla tanto en segundos como en fecha HTTP. Registrar el fallo al agotar los intentos.
- Un 404 u otro error HTTP definitivo se registra sin reintento. Rechazar respuestas vacías, sin contenido HTML reconocible o con tipo de contenido incompatible. Continuar con el siguiente documento.
- Para reanudar, omitir la descarga solo si el registro anterior identifica la misma URL y el archivo esperado existe, es HTML válido y coincide con tamaño y SHA-256 registrados. Registrar `skipped` y conservar la fecha original. Si falta o falla alguna comprobación, volver a descargar.
- Un fallo de escritura del HTML produce una fila `error` y no publica un archivo parcial. Si no se puede escribir el registro, finalizar con error de ejecución. Un manifiesto inválido también detiene la ejecución antes de realizar solicitudes.

## 4. Interfaces con otros módulos y ejemplos

M1 produce el manifiesto y determina `doc_id`. M3, M4 y M6 leen las filas `ok` o `skipped` del registro y abren `html_path` como UTF-8. Las filas `error` quedan disponibles para diagnóstico.

Ejemplo de entrada tomado del fixture.

```csv
doc_id,source_url,catalogue_url,discovered_at
8496bf8dba16cd78,https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html,https://books.toscrape.com/index.html,2026-12-31T00:00:00Z
```

Para esa fila, una descarga exitosa produce `data/raw/books/8496bf8dba16cd78.html` y una fila `ok` con su tamaño y hash calculados. En una segunda ejecución con el archivo verificado se registra `skipped`.

## 5. Criterios de aceptación y casos de prueba previstos

- [ ] Leer el contrato de M1 y generar una fila de registro por documento.
- [ ] Conservar bytes, tamaño y SHA-256 originales, incluidas las marcas de moneda UTF-8.
- [ ] Aplicar pausa, timeout, reintentos y `Retry-After` sin concurrencia.
- [ ] Reanudar solo capturas válidas y registrar fallos sin archivos parciales.
- [ ] Probar con sesión y reloj simulados un timeout seguido de éxito, un 404 sin reintento y un 429 con `Retry-After`.
- [ ] Probar respuestas no HTML, redirección fuera del host y fallo de escritura.
- [ ] Probar reanudación con archivo válido, ausente y corrupto.
- [ ] Revisar de forma independiente el esquema CSV, el aislamiento de rutas y el manejo de un registro ilegible. Las pruebas usarán fixtures locales sin red.
