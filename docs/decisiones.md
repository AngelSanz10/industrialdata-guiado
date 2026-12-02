# Registro de decisiones

## D-001 · Validación física frente a operativa y deduplicación por contenido (A1–A2)

- **Fecha, responsables e issue:** 02/12/2026 · Angel Sanz · Hito H3 (A1–A2: Ingesta y calidad).
- **Problema y restricciones:** En telemetría industrial llegan lecturas con zona horaria mixta, valores fuera de rango operativo (que deben conservarse para detectar incidencias en A3), valores físicamente imposibles, duplicados con distinto `event_id` o `ingested_at_utc`, y valores contradictorios para una misma clave `(sensor_id, timestamp_utc)`. En Windows/PowerShell puede aparecer `Â°C` junto a `°C`.
- **Alternativas consideradas:**
  1. Descartar en la ingesta cualquier lectura que supere `operational_max`.
  2. Deduplicar únicamente por `event_id` o por `machine_id`.
  3. Validar en A1 solo frente al rango físico (`physical_min`..`physical_max`), rejilla temporal y metadatos de sensor/catálogo sin mutar la entrada, y deduplicar en A2 por clave semántica `(sensor_id, timestamp_utc)` comprobando el contenido de negocio (`machine_id`, `variable`, `unit`, `value`).
- **Decisión y motivo:** Se elige la alternativa 3. Separar rango físico de rango operativo conserva anomalías de proceso para A3; deduplicar por contenido de negocio bajo `(sensor_id, timestamp_utc)` evita doble conteo de repeticiones (`S01`) y detecta conflictos de valor o colisiones de `event_id` (`S08`) enviándolos a *Quarantine* con trazabilidad.
- **Consecuencias y límites:** Los rechazos mantienen trazabilidad (`source_file`, `source_line`, `source_sha256`, `reason`) sin tocar `data/raw`. Prevalece la primera observación aceptada y se normalizan `°C` y `Â°C`.
- **Cómo se comprobará:** Ejecución de `pytest -k "A1 or A2"` y verificación de reconciliación `input == accepted_new + duplicates + rejected`.
- **Revisión y enlace a evidencia:** Verificado el 02/12/2026 con `7 passed` en `reports/evidencias/h3_a1_a2/pytest_a1_a2.txt` y `reports/evidencias/h3_a1_a2/pipeline_run_tras_a2.txt`.

## D-002 · Reglas de superación, estados operativos, energía e intensidad no evaluable (A3–A6)

- **Fecha, responsables e issue:** 02/12/2026 · Angel Sanz · Hito H4 (A3–A6: Análisis y calidad de indicadores).
- **Problema y restricciones:** Evaluar umbrales estrictos (`>`), distinguir consumo improductivo de paradas planificadas e imprevistas sin atribuir parada cuando se desconoce la producción, integrar potencia (`kW`) a energía (`kWh`) respetando huecos $> 1,5 \times \text{cadencia}$ sin extrapolar ni rellenar con ceros, y evitar divisiones por cero o comparaciones inválidas en `kWh/pieza correcta`.
- **Alternativas consideradas:**
  1. Asumir producción cero cuando falta información de producción o rellenar huecos de telemetría con el último valor conocido.
  2. Exigir `known_zero` para consumo improductivo y paradas, integrar solo tramos con $0 < \Delta t \le 1,5 \cdot \text{cadencia}$ recortados a `[inicio, fin)`, y devolver `None` en `intensidad` ante intervalos cruzados, `units_ok <= 0`, cobertura energética `< 0.95` o cobertura de producción `< 0.999999`.
- **Decisión y motivo:** Se elige la alternativa 2 para mantener coherencia física entre `kW` y `kWh` y no fabricar datos ni métricas engañosas ante lagunas de información.
- **Consecuencias y límites:** Las ventanas incompletas o con producción desconocida quedan excluidas de métricas comparables de intensidad, reduciendo cobertura analítica a cambio de fiabilidad.
- **Cómo se comprobará:** `pytest -k "A1 or A2 or A3 or A4 or A5 or A6"` y ejecución del pipeline sobre `/data/raw`.
- **Revisión y enlace a evidencia:** Verificado el 02/12/2026 (`15 passed` en `reports/evidencias/h4_a3_a6_pipeline/pytest_a1_a6.txt`; primer `run` con `31697` entradas, `31691` canónicas, `1` duplicado y `5` rechazados; repetición en `reports/evidencias/h4_a3_a6_pipeline/pipeline_run_success.txt` con `0` nuevos, `31692` duplicados y `6` episodios).

## D-003 · Agregación horaria equivalente en pandas y Spark (A7)

- **Fecha, responsables e issue:** 02/12/2026 · Angel Sanz · Hito H5 (A7: Comparación de motores).
- **Problema y restricciones:** Calcular `mean_power` y `n` por `machine_id` y hora UTC (`YYYY-MM-DD HH:00:00`) filtrando `variable == 'power'`, ordenando por `machine_id, hour` y devolviendo `pandas.DataFrame` con índice reiniciado.
- **Alternativas consideradas:**
  1. Delegar toda la agregación a un solo motor.
  2. Implementar `pandas_agregar` en pandas y `spark_agregar` con transformaciones nativas de PySpark (`F.to_timestamp`, `F.date_trunc`, `F.date_format`, `groupBy`, `agg`, `orderBy`) antes de `.toPandas()`.
- **Decisión y motivo:** Se implementa la alternativa 2 en `src/industrialdata/experimentos.py` para contrastar ambos motores bajo tolerancia `rtol=atol=1e-9`.
- **Consecuencias y límites:** En un único nodo (`Spark 4.0.3 local[2]`, 3 GB y 2 CPU) el arranque de JVM y planificación superan el tiempo de `pandas` en volúmenes de `31.691` y `101.211` filas.
- **Cómo se comprobará:** Suite completa de `pytest` (`36 passed`) y ejecución de `scripts/compare_spark.py` en `demo` y `volume100k`.
- **Revisión y enlace a evidencia:** Verificado el 02/12/2026 (`36 passed` en `reports/evidencias/h5_a7_experimentos/pytest_36_de_36.txt`; `equivalent: true` en `reports/evidencias/h5_a7_experimentos/compare_spark.txt` y `reports/evidencias/h5_a7_experimentos/spark_volume100k.txt`).

## D-004 · Conservación de evidencias ante bloqueo residual en `volume1m`

- **Fecha, responsables e issue:** 02/12/2026 · Angel Sanz · Hito H5 (Pruebas de volumen).
- **Problema y restricciones:** Tras interrumpir (`KeyboardInterrupt`) una primera ejecución de `validate_volume.py --minutes 46000 --name volume1m` una vez generadas las entradas, el segundo intento falló con `RuntimeError: Existe pipeline.lock; compruebe si hay una ejecución activa antes de retirarlo`.
- **Alternativas consideradas:**
  1. Borrar `/data/volume1m` y relanzar como si fuera una ejecución limpia.
  2. Conservar `/data/volume1m` y `data/reports/volume1m_*` sin manipular y documentar la causa exacta del fallo.
- **Decisión y motivo:** Se aplica la alternativa 2 siguiendo `docs/EXPERIMENTOS.md` para preservar la trazabilidad real del incidente.
- **Consecuencias y límites:** Queda pendiente completar con éxito una corrida íntegra del perfil `volume1m` (`46000` minutos) en el entorno.
-