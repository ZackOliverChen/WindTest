#!/usr/bin/env python3
"""
wind_climatology.py — Monthly-altitude wind climatology from METR data
Phase 2: Dask↔MySQL bridge — zero dependencies, uses mysql CLI directly
"""
import subprocess
import io
import pandas as pd
import dask.dataframe as dd
from dask import delayed
from distributed import Client
import time

# ── Config ───────────────────────────────────────────────────────────
SCHEDULER = 'tcp://192.168.1.61:8786'

COLUMNS = [
    'obs_time', 'altitude_km', 'zonal_wind',
    'meridional_wind', 'wind_error', 'meteor_count'
]

# ── Connect to Dask ──────────────────────────────────────────────────
client = Client(SCHEDULER)
print(f"Workers: {len(client.scheduler_info()['workers'])}")
print(f"Dashboard: http://192.168.1.61:8787\n")

# ── Parallel query via mysql CLI (zero deps) ─────────────────────────
@delayed
def query_month(year, month):
    """Each worker runs mysql CLI to fetch one month, returns a pandas DataFrame."""
    if month == 12:
        end = f"{year}-12-31"
    else:
        end = f"{year}-{month+1:02d}-01"

    sql = f"""
        SELECT obs_time, altitude_km, zonal_wind, meridional_wind,
               wind_error, meteor_count
        FROM wind_metr
        WHERE error_code = 0
          AND obs_time >= '{year}-{month:02d}-01'
          AND obs_time <  '{end}'
    """

    result = subprocess.run(
        ['mysql', '-h', '192.168.1.200', '-u', 'zack', 'Winds',
         '--batch', '--skip-column-names', '-e', sql],
        capture_output=True, text=True, timeout=30
    )

    if not result.stdout.strip():
        return pd.DataFrame(columns=COLUMNS + ['year', 'month'])

    df = pd.read_csv(
        io.StringIO(result.stdout),
        sep='\t', names=COLUMNS,
        parse_dates=['obs_time']
    )
    df['year']  = year
    df['month'] = month
    return df

# ── Launch 24 parallel queries (one per month) ───────────────────────
MONTHS = [(2024, m) for m in range(1, 13)] + [(2025, m) for m in range(1, 13)]
print(f"Launching {len(MONTHS)} queries (one per month) across {len(client.scheduler_info()['workers'])} workers...")

t0 = time.time()
delayed_dfs = [query_month(y, m) for y, m in MONTHS]
ddf = dd.from_delayed(delayed_dfs)

# ── Compute monthly-altitude climatology ─────────────────────────────
result = ddf.groupby(['year', 'month', 'altitude_km']).agg({
    'zonal_wind':      'mean',
    'meridional_wind': 'mean',
    'wind_error':      'mean',
    'meteor_count':    'sum',
}).compute()

elapsed = time.time() - t0
result = result.sort_index()
print(f"Done in {elapsed:.1f}s — {len(result)} rows\n")

# ── Sample ───────────────────────────────────────────────────────────
try:
    sample = result.loc[2024].head(8)
except KeyError:
    sample = result.head(8)
print(sample)

# ── Stats ────────────────────────────────────────────────────────────
print(f"\nZonal wind range:      {result['zonal_wind'].min():.1f} to {result['zonal_wind'].max():.1f} m/s")
print(f"Meridional wind range: {result['meridional_wind'].min():.1f} to {result['meridional_wind'].max():.1f} m/s")
print(f"Total meteor count:    {int(result['meteor_count'].sum())}")

client.close()
print("\nDone.")
