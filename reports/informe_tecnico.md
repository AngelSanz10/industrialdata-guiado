# Informe técnico de IndustrialData

- **Alumno:** Angel Sanz
- **Módulo / Centro:** Sistemas de Big Data (IABD) · IES Ataúlfo Argenta (Castro Urdiales, Cantabria)
- **Fecha:** 02/12/2026
- **Repositorio personal:** `https://github.com/AngelSanz10/industrialdata-guiado`
- **Commit / etiqueta:** Rama `main` (etiqueta `v1.0` al cierre de entrega)

---

## 1. Problema y alcance

### 1.1 Contexto y preguntas del responsable de planta
La práctica aborda el procesamiento y la explotación de datos de una planta industrial ficticia situada en el entorno de Castro Urdiales y Bizkaia, compuesta por seis máquinas (`M01`–`M06`: dos motores, dos bombas y dos compresores). Cada subsistema registra su actividad en fuentes separadas con distintos formatos, cadencias y niveles de fiabilidad: telemetría de sensores en formato JSONL, partes de producción en CSV, registros de mantenimiento en CSV y catálogo técnico en PostgreSQL.

El responsable de planta formula cuatro preguntas operativas clave sobre el funcionamiento del conjunto:
1. ¿Qué máquinas presentan anomalías sostenidas de temperatura o vibración, o lagunas de señal relevantes?
2. ¿Cuánto tiempo y qué energía se pierden en paradas planificadas, paradas imprevistas y consumos improductivos (potencia con producción cero conocida)?
3. ¿Cómo cambia la lectura de la planta cuando se separan los datos válidos de los duplicados, conflictos o periodos con información incompleta?
4. ¿Cuál es el consumo energético por pieza correcta (`kWh/pieza correcta`) y en qué casos el indicador no es comparable entre máquinas?

### 1.2 Objetivos y límites del alcance
El objetivo del sistema es construir un flujo reproducible de ingesta, validación, calidad, agregación y visualización que responda a estas preguntas con trazabilidad completa y sin alterar los datos originales.

El alcance incluye:
- Infraestructura contenerizada con Docker Compose (`db` en PostgreSQL, `simulator`, `pipeline`, `dashboard` y perfiles auxiliares de pruebas y `Spark 4.0.3 local[2]`).
- Implementación de las funciones de negocio `A1` a `A6` en `src/industrialdata/alumno.py` y las agregaciones comparativas `A7` (`pandas_agregar` y `spark_agregar`) en `src/industrialdata/experimentos.py`.
- Publicación de resultados en capas de almacenamiento (*Raw*, *Silver* en Parquet, *Gold* y *Quarantine*) y consulta mediante el panel Streamlit (`127.0.0.1:8501`, expuesto localmente en `8503:8501`).

Quedan explícitamente fuera del alcance los modelos de mantenimiento predictivo, el diagnóstico mecánico definitivo a partir de un simple umbral didáctico y las pruebas en clúster distribuido real (las pruebas de `Spark` se ejecutan en modo local `local[2]` con recursos limitados).

---

## 2. Arquitectura y modelo

### 2.1 Arquitectura por capas y servicios
El proyecto separa la generación de datos sintéticos, la persistencia de catálogo/cargas, el procesamiento por microlotes y la visualización:
- **`db` (PostgreSQL):** almacena el catálogo de máquinas, sensores, ventanas planificadas e histórico de ejecuciones/cargas para el recorrido estándar.
- **`simulator` (`industrialdata.generate`):** genera conjuntos reproducibles (por ejemplo, semilla `42`, escenario `--scenario demo`) con ficheros de telemetría `telemetry_*.jsonl`, `production.csv`, `maintenance.csv`, `manifest.json` y `escenarios_esperados.json` (empleado exclusivamente por la verificación externa, nunca por el detector).
- **`pipeline` (`industrialdata.run`):** lee las fuentes de entrada sin modificarlas, aplica validación y deduplicación (`A1`–`A2`), escribe las capas procesadas y calcula episodios (`A3`), estados operativos (`A4`), energía integrada (`A5`) e intensidad energética (`A6`).
- **`dashboard` (Streamlit):** presenta tres vistas sobre los datos publicados para inspección operativa.
- **`spark` (perfil `spark`):** imagen con `PySpark 4.0.3` y JDK configurada en `local[2]` (3 GB de memoria y 2 CPU en Compose) para ejecutar `spark_smoke.py`, `compare_spark.py` y comparativas por `DATA_ROOT`.

### 2.2 Modelo de datos, claves y contrato temporal
- **Clave semántica de telemetría:** `(sensor_id, timestamp_utc)`. Dos observaciones con el mismo `sensor_id` y el mismo instante normalizado en UTC representan la misma medición temporal del sensor.
- **Normalización temporal:** todas las marcas temporales (`timestamp_utc`, `ingested_at_utc`) deben incluir zona horaria explícita y se convierten a UTC en formato ISO-8601 (`Z`).
- **Intervalos y cadencia:** los intervalos de producción y mantenimiento se tratan como semiabiertos `[inicio, fin)`. La ventana de vigencia de catálogo se evalúa de forma inclusiva `[start, end]`, y la rejilla temporal de cada sensor se contrasta con su `expected_period_s`.
- **Cardinalidades y relaciones:** una máquina (`M01`–`M06`) dispone de uno o más sensores asociados en el catálogo con `machine_id`, `variable`, `unit`, `expected_period_s`, límites físicos (`physical_min`, `physical_max`) y límites operativos (`operational_max`). Las tablas de producción y mantenimiento se vinculan por `machine_id` y solapamiento temporal con los intervalos evaluados.

---

## 3. Proceso y decisiones de calidad

### 3.1 Ingesta, validación y deduplicación (`A1`–`A2`, decisión `D-001`)
En `A1` (`normalizar`) se valida cada registro sobre una copia sin mutar el diccionario original:
1. Se comprueba que el sensor exista en el catálogo