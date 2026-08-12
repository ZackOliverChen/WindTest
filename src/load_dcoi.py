#!/usr/bin/env python3
"""
load_dcoi.py — Parse DCOI wind files, output SQL INSERT statements.

Usage:
    python3 load_dcoi.py ./wind-data/DCOI_WIND > dcoi_data.sql
    mysql -h zack-storage -u zack -p Winds < dcoi_data.sql

Options:
    --dry-run    Parse files, print stats, don't output SQL
    --limit N    Only process first N files
"""

import argparse
import os
import re
import sys
from datetime import datetime, timedelta


# ── Missing-data sentinel values → None (→ NULL) ──────────────────────
DCOI_UT_MISSING    = -9999.9999
DCOI_UT_MISSING_2  = -999999.0
DCOI_WIND_MISSING  = -9999999999999.0

def clean_ut(v):
    if v is None: return None
    if v <= -999990 or v < 0 or v > 24.1: return None
    if abs(v - DCOI_UT_MISSING) < 0.01: return None
    if abs(v - DCOI_UT_MISSING_2) < 0.01: return None
    return v

def clean_wind(v):
    if v is None: return None
    if v <= DCOI_WIND_MISSING + 1: return None
    return v

def to_sql(v):
    """Format a Python value for SQL INSERT."""
    if v is None:
        return 'NULL'
    if isinstance(v, datetime):
        return f"'{v.strftime('%Y-%m-%d %H:%M:%S')}'"
    if isinstance(v, float):
        return f"{v:.6f}"
    if isinstance(v, int):
        return str(v)
    return str(v)


# ── Wavelength detection ───────────────────────────────────────────────
def detect_wavelength(filename, device_spec):
    basename = os.path.basename(filename)
    if '_557' in basename:
        return 557
    if '_630' in basename:
        return 630
    if device_spec:
        m = re.search(r'(\d{3})\s*nm', device_spec)
        if m:
            return int(m.group(1))
    return None


# ── Header parsing ─────────────────────────────────────────────────────
def parse_header(filepath):
    meta = {}
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            if not line.startswith('#'):
                break
            line = line.strip('#').strip()
            if line.startswith('DataStartTime:'):
                meta['data_start'] = line.split(':', 1)[1].strip()
            elif line.startswith('DeviceSpec:'):
                meta['device_spec'] = line.split(':', 1)[1].strip()
    return meta


# ── Parse data rows ────────────────────────────────────────────────────
def parse_rows(filepath):
    """Yield (z_ut, z_w, z_s, e_ut, e_w, e_s, w_ut, w_w, w_s, n_ut, n_w, n_s, s_ut, s_w, s_s) tuples."""
    in_data = False
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if line.startswith('#') or not line:
                continue
            if not in_data:
                if re.match(r'^\s*[znesw]_', line, re.IGNORECASE):
                    continue
                in_data = True
            parts = line.split()
            if len(parts) != 15:
                continue
            try:
                yield tuple(float(p) for p in parts)
            except ValueError:
                continue


# ── Date logic ──────────────────────────────────────────────────────────
def compute_obs_times(filepath, data_start_str, rows):
    """Handle midnight UT wrap. Returns list of datetime or None per row."""
    try:
        base_dt = datetime.strptime(data_start_str, "%Y-%m-%dT%H:%M:%S.%f")
    except ValueError:
        try:
            base_dt = datetime.strptime(data_start_str, "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            m = re.search(r'(\d{8})', os.path.basename(filepath))
            base_dt = datetime.strptime(m.group(1), "%Y%m%d") if m else datetime(2024, 1, 1)

    current_date = base_dt.date()
    prev_ut = -1.0
    obs_times = []

    for row in rows:
        z_ut = row[0]
        if z_ut is None or abs(z_ut - DCOI_UT_MISSING) < 0.01:
            obs_times.append(None)
            continue
        if prev_ut > 0 and z_ut < prev_ut - 1.0:
            current_date += timedelta(days=1)
        hours = int(z_ut)
        minutes = int((z_ut - hours) * 60)
        seconds = int(((z_ut - hours) * 60 - minutes) * 60)
        try:
            dt = datetime(current_date.year, current_date.month, current_date.day,
                         hours, minutes, seconds)
        except ValueError:
            dt = None
        obs_times.append(dt)
        prev_ut = z_ut

    return obs_times


# ── Instrument ID lookup (hardcoded from our INSERT) ────────────────────
# These are the IDs assigned during INSERT INTO instruments.
# If you change the INSERT order, update these.
PROFILE_IDS = {
    'DCOI_557': 1,
    'DCOI_630': 2,
}


# ── Main ───────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description='Convert DCOI files to SQL')
    parser.add_argument('data_dir', help='Path to DCOI_WIND directory')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=0, help='Max files to process')
    args = parser.parse_args()

    # Gather files
    files = []
    for root, dirs, filenames in os.walk(args.data_dir):
        for fn in sorted(filenames):
            if fn.endswith('.txt') and 'DCOI' in fn:
                files.append(os.path.join(root, fn))

    print(f"-- Found {len(files)} DCOI files", file=sys.stderr)

    if args.dry_run:
        total_rows = 0
        for fp in files[:args.limit] if args.limit else files:
            rows = list(parse_rows(fp))
            total_rows += len(rows)
        print(f"-- DRY RUN: {total_rows} rows from {len(files)} files", file=sys.stderr)
        return

    # Output SQL header
    print("USE Winds;")
    print("START TRANSACTION;")
    print()

    total_rows = 0

    file_list = files[:args.limit] if args.limit else files
    for fi, filepath in enumerate(file_list):
        meta = parse_header(filepath)
        wavelength = detect_wavelength(filepath, meta.get('device_spec', '')) if meta else None
        if wavelength not in (557, 630):
            continue

        profile = f'DCOI_{wavelength}'
        inst_id = PROFILE_IDS.get(profile)
        if inst_id is None:
            continue

        rows = list(parse_rows(filepath))
        if not rows:
            continue

        obs_times = compute_obs_times(filepath, meta.get('data_start', ''), rows)

        for i, row in enumerate(rows):
            ot = obs_times[i] if i < len(obs_times) else None
            if ot is None:
                continue

            print(f"INSERT IGNORE INTO wind_dcoi (instrument_id, obs_time, "
                  f"z_ut, z_wind, z_sigma, e_ut, e_wind, e_sigma, "
                  f"w_ut, w_wind, w_sigma, n_ut, n_wind, n_sigma, "
                  f"s_ut, s_wind, s_sigma) VALUES ("
                  f"{inst_id}, {to_sql(ot)}, "
                  f"{to_sql(clean_ut(row[0]))}, {to_sql(clean_wind(row[1]))}, {to_sql(clean_wind(row[2]))}, "
                  f"{to_sql(clean_ut(row[3]))}, {to_sql(clean_wind(row[4]))}, {to_sql(clean_wind(row[5]))}, "
                  f"{to_sql(clean_ut(row[6]))}, {to_sql(clean_wind(row[7]))}, {to_sql(clean_wind(row[8]))}, "
                  f"{to_sql(clean_ut(row[9]))}, {to_sql(clean_wind(row[10]))}, {to_sql(clean_wind(row[11]))}, "
                  f"{to_sql(clean_ut(row[12]))}, {to_sql(clean_wind(row[13]))}, {to_sql(clean_wind(row[14]))});")

            total_rows += 1

        if (fi + 1) % 50 == 0:
            print(f"-- [{fi+1}/{len(file_list)}] {os.path.basename(filepath)} ({total_rows} rows so far)",
                  file=sys.stderr)

    print()
    print("COMMIT;")
    print(f"\n-- Total rows: {total_rows}", file=sys.stderr)


if __name__ == '__main__':
    main()
