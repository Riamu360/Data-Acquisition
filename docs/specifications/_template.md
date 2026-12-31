# Plantilla de Especificación — Módulo MX: <Nombre>

- **Issue asociado:** `#<número>`
- **Responsable (Desarrollador):** `@<usuario>`
- **Revisor:** `@<usuario>`

## 1. Propósito
Breve descripción de qué resuelve el módulo y su rol en el pipeline.

## 2. Entradas, Salidas y Tipos de Datos
- **Entradas:** rutas/formatos, columnas esperadas y tipos.
- **Salidas:** archivos generados, codificación (UTF-8), esquema exacto y manejo de nulos.

## 3. Precondiciones, Restricciones y Manejo de Errores
- Precondiciones de ejecución.
- Restricciones del sitio / modelo / reproducibilidad.
- Comportamiento esperado ante fallos (HTTP 404/429, timeouts, campos ausentes, JSON inválido, etc.).

## 4. Interfaces con Otros Módulos y Ejemplos I/O
- Qué espera de módulos previos y qué garantiza a módulos posteriores.
- Ejemplo mínimo de entrada y salida esperada.

## 5. Criterios de Aceptación y Casos de Prueba Previstos
- [ ] Criterio verificable 1
- [ ] Criterio verificable 2
- [ ] Casos de prueba unitarios del desarrollador (mocks/fixtures)
- [ ] Casos de prueba independientes del revisor
