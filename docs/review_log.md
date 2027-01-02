# Registro de Revisiones, Pruebas y Uso de IA

## 1. Trazabilidad de Pull Requests (Mínimo 8 PRs de implementación)

| Módulo | Issue | PR | Desarrollador | Revisor | Pruebas ejecutadas | Commit integrado | Decisión |
|---|---|---|---|---|---|---|---|
| M1. Crawler | | | `@Riamu360` | `@Jona4325` | | | |
| M2. Downloader | | | `@Jona4325` | `@Riamu360` | | | |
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

## 3. Revisión de especificaciones

| Módulo | PR | Revisor | Verificación | Decisión |
|---|---|---|---|---|
| Spec M1 | [#24](https://github.com/Riamu360/Data-Acquisition/pull/24) | @Jona4325 | Diff de contrato y fixture; [CI test](https://github.com/Riamu360/Data-Acquisition/actions/runs/52897387584/job/163763685046) en verde; `python -m pytest -v tests -p no:cacheprovider`: 4 pruebas y 8 subpruebas aprobadas. | Aprobación tras verificar el contrato |

La prueba independiente `tests/test_m1_contract.py` comprueba los hashes del fixture, la eliminación del fragmento y la resolución de un enlace relativo desde una página del catálogo. La implementación del crawler se validará en el Issue #3.
