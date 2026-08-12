#!/usr/bin/env python3
"""
load_metr.py — Parse METR AWVP files, output SQL INSERT statements.

Usage:
    python3 load_metr.py ./wind-data/METR_AWVP > metr_data.sql
    mysql -h zack-storage -u zack -p Winds < metr_data.sql
"""

import argparse
import os
import re
import sys
from datetime import datetime, timedelta


PROFILE_ID = 3  # METR_AWVP

def to_sql(v):
    if v is None:
        return 'NULL'
    if isinstance(v, datetime):
        return f"'{v.strftime('%Y-%m-%d %H:%M:%S')}'"
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def clean_f(v, sentinel):
    return None if (v is None or abs(v - sentinel) < 0.01) else v

def clean_i(v, sentinel):
    return None if (v is None or v == sentinel) else v


def parse_file(filepath):
    rows = []
    m = re.search(r'_(\d{8})\d{6}_', os.path.basename(filepath))
    if not m:
        return None, []
    obs_date = datetime.strptime(m.group(1), "%Y%m%d").date()
    in_data = False
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if not in_data:
                if re.match(r'^\s*Hour|^\s*----', line):
                    in_data = True
                continue
            parts = line.split()
            if len(parts) < 7:
                continue
            try:
                rows.append((
                    int(parts[0]), float(parts[1]), int(parts[2]),
                    float(parts[3]), float(parts[4]), float(parts[5]),
                    int(parts[6]),
                    float(parts[7]) if len(parts) > 7 else 99.9,
                    float(parts[8]) if len(parts) > 8 else 99999999.9,
                ))
            except (ValueError, IndexError):
                continue
    return obs_date, rows


def main():
    parser = argparse.ArgumentParser(description='Convert METR files to SQL')
    parser.add_argument('data_dir', help='Path to METR_AWVP directory')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    files = []
    for root, dirs, filenames in os.walk(args.data_dir):
        for fn in sorted(filenames):
            if fn.endswith('.txt') and 'METR' in fn and 'AWVP' in fn:
                files.append(os.path.join(root, fn))

    print(f"-- Found {len(files)} METR AWVP files", file=sys.stderr)

    if args.dry_run:
        total = 0
        for fp in files:
            obs_date, rows = parse_file(fp)
            total += len(rows)
        print(f"-- DRY RUN: {total} rows from {len(files)} files", file=sys.stderr)
        return

    print("USE Winds;")
    print("START TRANSACTION;")
    print()

    total = 0
    for fi, fp in enumerate(files):
        obs_date, rows = parse_file(fp)
        if obs_date is None or not rows:
            continue

        for (hour, elev, ecode, zonal, merid, verr, metcnt, snr, pwr) in rows:
            ot = datetime.combine(obs_date, datetime.min.time()) + timedelta(hours=hour)
            print(f"INSERT IGNORE INTO wind_metr (instrument_id, obs_time, altitude_km, error_code, "
                  f"zonal_wind, meridional_wind, wind_error, meteor_count, snr, power) VALUES ("
                  f"{PROFILE_ID}, {to_sql(ot)}, {elev:.1f}, {to_sql(clean_i(ecode, 99))}, "
                  f"{to_sql(clean_f(zonal, 9999.9))}, {to_sql(clean_f(merid, 9999.9))}, "
                  f"{to_sql(clean_f(verr, 999.9))}, {to_sql(clean_i(metcnt, 99999))}, "
                  f"{to_sql(clean_f(snr, 99.9))}, {to_sql(clean_f(pwr, 99999999.9))});")
            total += 1

        if (fi + 1) % 200 == 0:
            print(f"-- [{fi+1}/{len(files)}] {os.path.basename(fp)} ({total} rows so far)", file=sys.stderr)

    print()
    print("COMMIT;")
    print(f"\n-- Total rows: {total}", file=sys.stderr)


if __name__ == '__main__':
    main()
