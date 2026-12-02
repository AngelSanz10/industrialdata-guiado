"""TU TRABAJO. Los contratos completos y ejemplos están en docs/GUIA.md.
No importes soluciones externas ni leas escenarios_esperados.json desde el detector.
Las funciones deben trabajar con los argumentos recibidos, sin valores fijos de la demo.
"""
import math
from .common import timestamp, iso


def _same_unit(actual, expected):
    if actual == expected:
        return True
    celsius_variants = {'°C', 'Â°C'}
    return actual in celsius_variants and expected in celsius_variants


def normalizar(row, sensor, catalog):
    """A1. Devuelve una COPIA validada y con fechas UTC, o lanza ValueError.
    Comprueba máquina/variable/unidad contra sensor; fechas con zona; ventana
    inclusiva del catálogo; valor numérico finito (no bool), rango FÍSICO y rejilla.
    Una superación del rango operativo se conserva. No modifiques row.
    """
    if not isinstance(row, dict) or not isinstance(sensor, dict) or not isinstance(catalog, dict):
        raise ValueError('invalid_input_types')

    out = dict(row)

    if out.get('machine_id') != sensor.get('machine_id'):
        raise ValueError('invalid_machine_id')
    if out.get('variable') != sensor.get('variable'):
        raise ValueError('variable_mismatch')
    if not _same_unit(out.get('unit'), sensor.get('unit')):
        raise ValueError('unit_mismatch')

    if 'timestamp_utc' not in out or 'ingested_at_utc' not in out:
        raise ValueError('missing_timestamps')

    ts = timestamp(out['timestamp_utc'])
    ing = timestamp(out['ingested_at_utc'])

    cat_start = timestamp(catalog['start'])
    cat_end = timestamp(catalog['end'])
    if not (cat_start <= ts <= cat_end):
        raise ValueError('outside_catalog_window')

    period = sensor.get('expected_period_s')
    if period is not None:
        if isinstance(period, bool) or not isinstance(period, (int, float)) or not math.isfinite(period) or period <= 0:
            raise ValueError('invalid_period')
        delta_s = (ts - cat_start).total_seconds()
        remainder = delta_s % period
        if not (math.isclose(remainder, 0.0, abs_tol=1e-9) or math.isclose(remainder, period, abs_tol=1e-9)):
            raise ValueError('off_grid')

    val = out.get('value')
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
        raise ValueError('invalid_value')

    phys_min = sensor.get('physical_min')
    phys_max = sensor.get('physical_max')
    if phys_min is not None and val < phys_min:
        raise ValueError('below_physical_min')
    if phys_max is not None and val > phys_max:
        raise ValueError('above_physical_max')

    out['timestamp_utc'] = iso(ts)
    out['ingested_at_utc'] = iso(ing)
    return out


def _same_value(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-12)
    return a == b

def clasificar(row, previous, event_collision=False):
    """A2. Devuelve 'new' o 'duplicate'; conflicto -> ValueError.
    event_collision -> event_id_collision. Si previous existe, comparar
    machine_id, variable, unit y value; diferencia -> conflicting_value.
    Mismo contenido de negocio = duplicado aunque cambien event_id o recepción.
    """
    if event_collision:
        raise ValueError('event_id_collision')

    if previous is None:
        return 'new'

    if (
        row.get('machine_id') != previous.get('machine_id')
        or row.get('variable') != previous.get('variable')
        or not _same_unit(row.get('unit'), previous.get('unit'))
        or not _same_value(row.get('value'), previous.get('value'))
    ):
        raise ValueError('conflicting_value')

    return 'duplicate'

def superaciones(values, limit):
    """A3. Lista de bool: valor estrictamente mayor que limit.
    La agrupación temporal, 5/3 muestras y corte de huecos ya están proporcionados.
    """
    if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not math.isfinite(limit):
        raise ValueError('invalid_limit')

    result = []
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError('invalid_value')
        result.append(bool(v > limit))
    return result

def estados(known_zero, values, planned, idle_kw):
    """A4. Dict con listas bool: idle_consumption, planned_stop, unplanned_stop.
    known_zero implica producción conocida y cero unidades (correctas+rechazadas).
    Consumo improductivo: cero producción y potencia > umbral.
    Parada: cero producción y potencia <= umbral; dividir según planned.
    No afirmar parada/consumo improductivo cuando producción es desconocida.
    """
    if isinstance(idle_kw, bool) or not isinstance(idle_kw, (int, float)) or not math.isfinite(idle_kw):
        raise ValueError('invalid_idle_kw')

    n = len(known_zero)
    if not (len(values) == n and len(planned) == n):
        raise ValueError('length_mismatch')

    idle_consumption = []
    planned_stop = []
    unplanned_stop = []

    for kz, val, pl in zip(known_zero, values, planned):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError('invalid_value')

        kz_bool = bool(kz)
        pl_bool = bool(pl)

        if not kz_bool:
            idle_consumption.append(False)
            planned_stop.append(False)
            unplanned_stop.append(False)
        elif val > idle_kw:
            idle_consumption.append(True)
            planned_stop.append(False)
            unplanned_stop.append(False)
        else:
            idle_consumption.append(False)
            planned_stop.append(pl_bool)
            unplanned_stop.append(not pl_bool)

    return {
        'idle_consumption': idle_consumption,
        'planned_stop': planned_stop,
        'unplanned_stop': unplanned_stop,
    }

def _ensure_tz_aware(dt):
    if not hasattr(dt, 'tzinfo') or dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        raise ValueError('timezone_required')
    return dt


def energia(times, values, start, end, cadence=60):
    """A5. Devuelve (kWh, segundos cubiertos) para [start,end).
    Fechas ordenadas con zona. Retención del valor izquierdo entre muestras.
    Solo huecos positivos <= 1.5*cadence; recortar al periodo; no extrapolar.
    """
    if isinstance(cadence, bool) or not isinstance(cadence, (int, float)) or not math.isfinite(cadence) or cadence <= 0:
        raise ValueError('invalid_cadence')

    start_dt = _ensure_tz_aware(start)
    end_dt = _ensure_tz_aware(end)

    if len(times) != len(values):
        raise ValueError('length_mismatch')

    norm_times = []
    norm_vals = []
    prev_t = None
    for t, val in zip(times, values):
        t_dt = _ensure_tz_aware(t)
        if prev_t is not None and t_dt < prev_t:
            raise ValueError('unsorted_times')
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError('invalid_value')
        norm_times.append(t_dt)
        norm_vals.append(float(val))
        prev_t = t_dt

    if end_dt <= start_dt or len(norm_times) < 2:
        return (0.0, 0)

    max_gap_s = 1.5 * float(cadence)
    total_kwh = 0.0
    covered_seconds = 0.0

    for i in range(len(norm_times) - 1):
        t0 = norm_times[i]
        t1 = norm_times[i + 1]
        dt_s = (t1 - t0).total_seconds()
        if dt_s <= 0 or dt_s > max_gap_s:
            continue

        left = t0 if t0 > start_dt else start_dt
        right = t1 if t1 < end_dt else end_dt
        if right > left:
            seg_s = (right - left).total_seconds()
            covered_seconds += seg_s
            total_kwh += norm_vals[i] * (seg_s / 3600.0)

    if covered_seconds == 0:
        return (0.0, 0)

    return (total_kwh, covered_seconds)

def _is_finite_number(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x)


def intensidad(kwh, units_ok, energy_coverage, production_coverage, crossing):
    """A6. kWh/pieza correcta o None si no es evaluable.
    Requiere cobertura energética >= .95, producción >= .999999,
    ausencia de intervalos cruzados y units_ok > 0. No inventar ceros.
    """
    if bool(crossing):
        return None
    if not all(_is_finite_number(v) for v in (kwh, units_ok, energy_coverage, production_coverage)):
        return None
    if units_ok <= 0:
        return None
    if energy_coverage < 0.95:
        return None
    if production_coverage < 0.999999:
        return None

    return float(kwh) / float(units_ok)