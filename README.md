# IndustrialData · Versión guiada individual

**UT1 · Sistemas de Big Data (IABD) · RA1 · IES Ataúlfo Argenta · Castro Urdiales**

Plataforma de datos industrial sobre seis máquinas (`M01`–`M06`), cuatro fuentes de datos (telemetría JSONL, producción CSV, mantenimiento CSV y catálogo PostgreSQL), escenarios `S01`–`S08`, canalización por capas (*Raw*, *Silver* Parquet, *Gold* y *Quarantine*), publicación atómica en *snapshots* y panel interactivo en Streamlit (`DASHBOARD_PORT`, por defecto `8503`).

- **Autor:** Angel Sanz
- **Repositorio:** `https://github.com/AngelSanz10/industrialdata-guiado`
- **Referencia de entrega:** rama `main`, commit `fe53e3f` y etiqueta `v1.0`

---

## 1. Qué viene proporcionado y qué he completado

El código base del enunciado **no** acredita por sí solo la autoría individual: los módulos de infraestructura, simulación y orquestación vienen preparados, mientras que las reglas de validación, calidad, indicadores y comparativa de motores son aportación individual. El detector **no** lee `escenarios_esperados.json`.

| Componente / ámbito | Estado | Aportación y alcance |
|---|---|---|
| Docker Compose, PostgreSQL (`db`) y volumen `industrialdata-guiado_pgdata` | Proporcionado y verificado | Entorno contenerizado y comprobado con `check_infra.py` y `pytest -q -m infra` |
| Simulador (`src/industrialdata/generate.py`) y catálogo SQL | Proporcionado | Generación reproducible en `data/raw/` y `data/late/` (semilla `42`, `--scenario demo`) |
| Ingesta base (`ingest.py`), análisis base (`analyze.py`), orquestación (`run.py`) y panel (`dashboard/app.py`) | Proporcionado | Conserva trazabilidad, escritura Avro y puntero atómico `current.json` -> `snapshots/<run_id>/` (`silver/telemetry.parquet`, `gold/episodes.parquet`, `gold/metrics.parquet`, `gold/quality.parquet`) |
| `src/industrialdata/alumno.py` (`A1`–`A6`) | **Completado individualmente** | Normalización sin mutación y validación física frente a operativa (`A1`); deduplicación por `(sensor_id, timestamp_utc)` y rechazo de conflictos (`A2`); superaciones estrictas (`A3`); estados operativos exigiendo `known_zero` (`A4`); energía integrada con corte por huecos (`A5`); intensidad energética condicionada a cobertura (`A6`) |
| `src/industrialdata/experimentos.py` (`A7`) | **Completado individualmente** | Agregación horaria UTC (`YYYY-MM-DD HH:00:00`) para `variable == 'power'` en `pandas_agregar` y `spark_agregar` (`PySpark 4.0.3` en `local[2]`), devolviendo `pandas.DataFrame` ordenado por `machine_id, hour` con índice reiniciado |
| Documentación, evidencias, informe y vídeo | **Completado individualmente** | Registro en [`docs/decisiones.md`](docs/decisiones.md), evidencias en [`reports/evidencias/`](reports/evidencias/), informe en [`reports/informe_tecnico.md`](reports/informe_tecnico.md) y vídeo de demostración (3–5 min) |

---

## 2. Arranque y generación de datos

Ejecuta todo desde la raíz del repositorio en PowerShell (no hace falta instalar Python ni PostgreSQL en Windows; solo Git y Docker Desktop con motor Linux):

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose build pipeline
docker compose up -d --wait db dashboard
docker compose run --rm pipeline python scripts/check_infra.py
docker compose run --rm pipeline python -m pytest -q -m infra
docker compose run --rm simulator
notebooks/ Cuaderno guiado de evidencias

docs/ Enunciado, guía y evidencias
