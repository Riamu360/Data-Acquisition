# Registro de Revisiones, Pruebas y Uso de IA

## 1. Trazabilidad de Pull Requests (Mínimo 8 PRs de implementación)

| Módulo | Issue | PR | Desarrollador | Revisor | Pruebas ejecutadas | Commit integrado | Decisión |
|---|---|---|---|---|---|---|---|
| M1. Crawler | [#3](https://github.com/Riamu360/Data-Acquisition/issues/3) | [#27](https://github.com/Riamu360/Data-Acquisition/pull/27) | `@Riamu360` | `@Jona4325` | 13 pruebas, 8 subpruebas; adaptador sin red y CI en verde | `163af9a` | Aprobado tras corrección |
| M2. Downloader | [#5](https://github.com/Riamu360/Data-Acquisition/issues/5) | [#28](https://github.com/Riamu360/Data-Acquisition/pull/28) | `@Jona4325` | `@Riamu360` | 21 pruebas y 8 subpruebas integradas; [CI en verde](https://github.com/Riamu360/Data-Acquisition/actions/runs/53312894101/job/165103862494) | `6a72284` | Aprobado tras resolver el conflicto de documentación |
| M3. Extractor clásico | | | `@Riamu360` | `@Jona4325` | | | |
| M4. Extractor LLM | | | `@Jona4325` | `@Riamu360` | | | |
| M5. Validación | | | `@Riamu360` | `@Jona4325` | | | |
| M6. Corpus | | | `@Jona4325` | `@Riamu360` | | | |
| M7. Motor de búsqueda | | | `@Riamu360` | `@Jona4325` | | | |
| M8. Evaluación RI | | | `@Jona4325` | `@Riamu360` | | | |

---

## 2. Bitácora de Uso de IA y Verificación Independiente (*The Plausibility Trap*)

> Registrar únicamente prompts relevantes, supuestos verificados, sugerencias aceptadas o rechazadas, errores detectados y evidencia (sin secretos ni historiales completos innecesarios).

### Plantilla de entrada

- **Fecha / Módulo:** YYYY-MM-DD — MX
- **Responsable:** `@usuario`
- **Herramienta / Modelo:**
- **Objetivo / Prompt resumido:**
- **Supuestos verificados contra HTML/datos reales:**
- **Errores detectados o sugerencias rechazadas:**
- **Evidencia de verificación independiente:**

### 2027-01-02 — M1 (`src/crawler.py`)

- **Fecha / Módulo:** 2027-01-02 — M1 Crawler
- **Responsable:** `@Riamu360`
- **Herramienta / Modelo:** Asistente IA en Antigravity
- **Objetivo / Prompt resumido:** Implementar `src/crawler.py` y pruebas unitarias conforme a `docs/specifications/m1_crawler.md`.
- **Supuestos verificados contra HTML/datos reales:** Se validó que el sitio omite `charset` en `Content-Type: text/html` y que las rutas relativas cambian entre `index.html` (`catalogue/...`) y `catalogue/page-2.html` (`in-her-wake_980/...`); también se comprobó que `page-50.html` carece de `li.next`.
- **Errores detectados o sugerencias rechazadas:** Se validó que los `doc_id` de prueba coincidieran exactamente con `SHA-256[:16]` de la URL normalizada y se añadieron comprobaciones de redirección fuera de dominio y respuestas no HTML.
- **Evidencia de verificación independiente:** Suite `pytest -v` (`11 passed, 8 subtests passed`) y ejecución real secuencial con `--delay 1.0` (`pages_visited=50`, `urls_found=1000`, `duplicates_discarded=0`, `errors=0`, `1000` hashes SHA-256 válidos).

## 3. Revisión de especificaciones

| Módulo | PR | Revisor | Verificación | Decisión |
|---|---|---|---|---|
| Spec M1 | [#24](https://github.com/Riamu360/Data-Acquisition/pull/24) | @Jona4325 | Diff de contrato y fixture; [CI test](https://github.com/Riamu360/Data-Acquisition/actions/runs/52897387584/job/163763685046) en verde; `python -m pytest -v tests -p no:cacheprovider`: 4 pruebas y 8 subpruebas aprobadas. | Aprobación tras verificar el contrato |
| Exploración (#1) | [#25](https://github.com/Riamu360/Data-Acquisition/pull/25) | @Riamu360 | Verificación directa de los selectores CSS de `docs/data_dictionary.md` sobre las 5 fichas HTTP reales (100% coincidencia en UPC, precio, rating, stock, reseñas y longitud); `pytest -v` local (`2 passed, 8 subtests passed`) y CI `test` en verde. | Aprobado e integrado (`64b71df`) |
| Spec M2 | [#26](https://github.com/Riamu360/Data-Acquisition/pull/26) | @Riamu360 | Contraste de `docs/specifications/m2_downloader.md` contra la Sección 7 y el contrato M1; ejecución local de `pytest -v` (`4 passed, 8 subtests passed`) y CI `test` en verde. | Aprobado e integrado (`763f4d2`) |

La prueba independiente `tests/test_m1_contract.py` comprueba los hashes del fixture, la eliminación del fragmento y la resolución de un enlace relativo desde una página del catálogo. La implementación del crawler se validará en el Issue #3.

## 4. Revisión de implementaciones

- **M1, PR [#27](https://github.com/Riamu360/Data-Acquisition/pull/27):** @Jona4325 detectó una solicitud externa mediante un adaptador simulado. Tras la corrección `35bb55d`, la prueba confirmó que solo se solicitó la URL original. Pasaron 13 pruebas y 8 subpruebas con conexiones bloqueadas. Aprobado e integrado en `163af9a`.

### 2027-01-02 — M2 (`src/downloader.py`)

- **Responsable:** @Jona4325
- **Herramienta / Modelo:** Codex
- **Objetivo:** Implementar la descarga secuencial, reintentos, reanudación y registro según la especificación M2.
- **Supuestos verificados:** Se descargaron tres fichas del fixture sin imágenes. La segunda ejecución omitió las tres tras verificar tamaño y SHA-256.
- **Verificación:** `python -m pytest -v` aprobó 12 pruebas y 8 subpruebas. Las pruebas usan sesiones simuladas.
- **Limitación de la prueba inicial:** Se usó el fixture de tres fichas. La captura completa se verificó después de integrar M1 y M2.

### Captura completa de M2

- **Fecha / Responsable:** 2027-01-02 — @Jona4325.
- **Ejecución:** `python -m src.downloader --delay 1.0` sobre el manifiesto integrado. Resultado `ok=1000 skipped=0 error=0`.
- **Verificación:** `python scripts/verify_capture.py --report data/raw/acquisition_report.json` confirmó 1.000 HTML, 1.000 filas de registro, tamaños y SHA-256 coincidentes. Cobertura de adquisición del 100 %.
- **Datos:** 19.378.045 bytes de HTML originales en `data/raw/books/`. El manifiesto y el registro permiten rastrear cada archivo.

## 5. Muestra y especificaciones posteriores

| Entregable | PR | Revisor | Evidencia | Decisión |
|---|---|---|---|---|
| Muestra (#6) | [#30](https://github.com/Riamu360/Data-Acquisition/pull/30) | @Jona4325 | Regeneración con semilla 42 idéntica al CSV; 50 categorías, 25 fichas por anotador y dos descripciones ausentes verificadas. 23 pruebas y 8 subpruebas aprobadas. | Integrado en `603bccc` |
| Spec M3 (#8) | [#31](https://github.com/Riamu360/Data-Acquisition/pull/31) | @Jona4325 | Contrato de 13 campos, nulos, UTF-8, duplicados y casos de prueba contrastados con M2 y el notebook. CI en verde tras actualizar main. | Integrado en `e8e6c2e` |
