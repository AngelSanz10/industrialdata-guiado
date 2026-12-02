"""A7: completar la misma agregación en ambos motores. Leer docs/EXPERIMENTOS.md."""
import pandas as pd


def pandas_agregar(df):
    """Solo power; agrupar por machine_id y hora UTC.
    Devolver DataFrame: machine_id, hour (YYYY-MM-DD HH:00:00), mean_power, n.
    n cuenta observaciones. Ordenar machine_id/hour y reiniciar índice.
    """
    cols = ['machine_id', 'hour', 'mean_power', 'n']
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=cols)

    power_df = df[df['variable'] == 'power'].copy()
    if len(power_df) == 0:
        return pd.DataFrame(columns=cols)

    ts_utc = pd.to_datetime(power_df['timestamp_utc'], utc=True)
    power_df['hour'] = ts_utc.dt.strftime('%Y-%m-%d %H:00:00')
    power_df['value'] = pd.to_numeric(power_df['value'], errors='raise')

    grouped = (
        power_df.groupby(['machine_id', 'hour'], as_index=False)
        .agg(mean_power=('value', 'mean'), n=('value', 'count'))
    )
    grouped['mean_power'] = grouped['mean_power'].astype(float)
    grouped['n'] = grouped['n'].astype(int)
    grouped = grouped.sort_values(['machine_id', 'hour']).reset_index(drop=True)
    return grouped[cols]


def spark_agregar(df):
    """Mismo contrato que pandas_agregar. Recibe Spark DataFrame, devuelve pandas.
    Usar operaciones Spark antes de recoger la agregación con toPandas().
    """
    from pyspark.sql import functions as F

    cols = ['machine_id', 'hour', 'mean_power', 'n']
    ts_col = F.to_timestamp(F.col('timestamp_utc'))
    hour_col = F.date_format(F.date_trunc('hour', ts_col), 'yyyy-MM-dd HH:00:00')

    agg_df = (
        df.filter(F.col('variable') == 'power')
        .withColumn('hour', hour_col)
        .withColumn('value', F.col('value').cast('double'))
        .groupBy('machine_id', 'hour')
        .agg(
            F.avg('value').cast('double').alias('mean_power'),
            F.count('*').cast('int').alias('n'),
        )
        .orderBy('machine_id', 'hour')
    )

    pdf = agg_df.toPandas()
    if len(pdf) == 0:
        return pd.DataFrame(columns=cols)

    pdf['mean_power'] = pdf['mean_power'].astype(float)
    pdf['n'] = pdf['n'].astype(int)
    pdf = pdf.sort_values(['machine_id', 'hour']).reset_index(drop=True)
    return pdf[cols]