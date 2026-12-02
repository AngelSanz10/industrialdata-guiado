# Informe técnico de IndustrialData

- **Alumno:** Angel Sanz
- **Fecha:** 02/12/2026 (en progreso)
- **Repositorio personal:** `https://github.com/AngelSanz10/industrialdata-guiado` *(comprobar URL exacta antes de entregar)*
- **Commit / etiqueta:** Por completar en cierre `v1.0`

---

## 1. Problema y alcance

La planta industrial ficticia ubicada en el entorno de Castro Urdiales y Bizkaia cuenta con seis máquinas (`M01`–`M06`: dos motores, dos bombas y dos compresores) cuyas fuentes de información —telemetría de sensores, partes de producción, registros de mantenimiento y catálogo técnico— se generan por separado. El responsable de planta necesita identificar qué máquinas presentan anomalías operativas, distinguir paradas planificadas de imprevistas y consumos improductivos, evaluar el consumo energético por pieza correcta y conocer qué conclusiones están limitadas por datos incompletos o rechazados.

El alcance obligatorio de la plataforma cubre una arquitectura reproducible mediante Docker y Docker Compose con PostgreSQL (`db`), generador de escenarios (`simulator`), procesamiento por microlotes en Python (`pipeline`) con almacenamiento en capas (*Raw*, *Silver* en Parquet, *Gold* y *Quarantine*) y un panel Streamlit (`dashboard`) de tres vistas. Todos los datos son sintéticos y los umbrales tienen carácter didáctico; las alertas por umbral detectan desviaciones operativas explicables, sin constituir diagnóstico mecánico real ni requerir modelos predictivos.

## 2. Arquitectura y modelo

El flujo de datos sigue una arquitectura por capas desacoplada:
1. **Generación y catálogo:** el simulador (`industrialdata.generate --seed 42 --scenario demo`) escribe los ficheros originales en `data/raw` (`telemetry_*.jsonl`, `production.csv`, `maintenance.csv`) junto con `manifest.json` y `escenarios_esperados.json` (archivo exclusivo de verificación, nunca leído por el detector). PostgreSQL almacena el catálogo de máquinas, sensores, ventanas planificadas y registro de cargas.
2. **Ingesta y calidad (`Silver` y `Quarantine`):** el pipeline lee `data/raw` sin modificar los ficheros originales, conserva procedencia (`source_file`, `source_line`, `source_sha256`, `first_run_id`) y separa observaciones válidas en Parquet de los registros rechazados o conflictivos.
3. **Análisis y publicación (`Gold`):** consolida episodios de anomalía, estados operativos, energía integrada (kWh) e intensidad energética (kWh/pieza correcta) para alimentar el panel en `127.0.0.1:8501` (mapeado localmente en el puerto `8503:8501`).

**Claves y contrato temporal:**
- La clave semántica de una observación de telemetría es `(sensor_id, timestamp_utc)`.
- Todos los instantes se validan con zona horaria explícita y se normalizan a UTC en formato ISO-8601 (`Z`).
- Los intervalos de producción y mantenimiento siguen el convenio semiabierto `[inicio, fin)`, verificando ausencia de solapamientos de producción por máquina y pertenencia a la ventana del catálogo.

## 3. Proceso y decisiones de calidad

En la fase de ingesta (`ingest.py` junto con `A1` y `A2` en `src/industrialdata/alumno.py`) se aplican controles estrictos antes de aceptar cualquier observación:
- **Validación y normalización (`A1 · normalizar`):** se trabaja sobre una copia del registro para no mutar la entrada. Se verifica correspondencia de `machine_id`, `variable` y `unit` frente al catálogo del sensor (tolerando la variante de codificación `°C`/`Â°C`), presencia de zona horaria en `timestamp_utc` e `ingested_at_utc`, pertenencia a la ventana inclusiva del catálogo `[start, end]`, alineación con la rejilla temporal (`expected_period_s`) y validez numérica finita (`not bool`, `math.isfinite`) dentro del rango **físico** (`physical_min`..`physical_max`). Las superaciones del rango operativo (`operational_max`) se conservan deliberadamente para ser evaluadas en fases posteriores (ver decisión `D-001`).
- **Deduplicación y conflictos (`A2 · clasificar`):** bajo la política de que la primera observación aceptada prevalece, si llega un registro con la misma clave `(sensor_id, timestamp_utc)` y el mismo contenido de negocio (`machine_id`, `variable`, `unit`, `value`), se clasifica como `duplicate` aunque cambie su `event_id` o su hora de recepción. Si el contenido difiere (`conflicting_value`) o si un mismo `event_id` aparece asociado a otra clave temporal/sensor (`event_id_collision`), se lanza `ValueError` y el registro pasa a *Quarantine* con su motivo y trazabilidad completa, garantizando la invariante `input == accepted_new + duplicates + rejected`.

*(Pendiente de completar tras A3–A6: detección de superaciones, clasificación de estados con producción desconocida, integración energética con retención limitada a $1,5\times$ cadencia, lotes tardíos y publicación atómica).*

## 4. Hallazgos

*(Pendiente de completar tras ejecutar el pipeline completo en H4).*

## 5. Verificación, rendimiento y coste

*(Pendiente de completar con resultados de `P01–P11` y experimentos `A7` en H5).*

## 6. Limitaciones y siguiente iteración

*(Pendiente de completar en H6).*

## 7. Fuentes, ayudas y aportaciones

*(Enlazado con `docs/decisiones.md` y registro de commits/issues al cierre).*

## Anexos

- **Evidencias H3 (A1–A2):** `reports/evidencias/h3_a1_a2/pytest_a1_a2.txt` y `reports/evidencias/h3_a1_a2/pipeline_run_tras_a2.txt`.