#!/usr/bin/env python3
"""
load_lidar.py — Parse MUWL HWSL files, output SQL INSERT statements.

Usage:
    python3 load_lidar.py ./wind-data/MUWL_HWSL > lidar_data.sql
    mysql -h zack-storage -u zack -p Winds < lidar_data.sql
"""

import argparse
import os
import re
import sys
from datetime import datetime


PROFILE_ID = 4  # MUWL_HWSL

def to_sql(v):
    if v is None:
        return 'NULL'
    if isinstance(v, datetime):
        return f"'{v.strftime('%Y-%m-%d %H:%M:%S')}'"
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def parse_file(filepath):
    rows = []
    obs_time = None
    in_data = False
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith('#'):
                if line.startswith('#DataTime:'):
                    ts = line.split(':', 1)[1].strip()
                    try:
                        obs_time = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%f")
                    except ValueError:
                        try:
                            obs_time = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S")
                        except ValueError:
                            pass
                continue
            if not in_data:
                if re.match(r'^\s*Elev|^\s*----', line):
                    in_data = True
                continue
            parts = line.split()
            if len(parts) < 5:
                continue
            try:
                rows.append((
                    float(parts[0]),
                    None if parts[1].lower() == 'nan' else float(parts[1]),
                    None if parts[2].lower() == 'nan' else float(parts[2]),
                    None if parts[3].lower() == 'nan' else float(parts[3]),
                    None if parts[4].lower() == 'nan' else float(parts[4]),
                ))
            except (ValueError, IndexError):
                continue
    return obs_time, rows


def main():
    parser = argparse.ArgumentParser(description='Convert LIDAR files to SQL')
    parser.add_argument('data_dir', help='Path to MUWL_HWSL directory')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    files = []
    for root, dirs, filenames in os.walk(args.data_dir):
        for fn in sorted(filenames):
            if fn.endswith('.txt') and 'MUWL' in fn and 'HWSL' in fn:
                files.append(os.path.join(root, fn))

    print(f"-- Found {len(files)} LIDAR HWSL files", file=sys.stderr)

    if args.dry_run:
        total = 0
        for fp in files:
            obs_time, rows = parse_file(fp)
            total += len(rows)
        print(f"-- DRY RUN: {total} rows from {len(files)} files", file=sys.stderr)
        return

    print("USE Winds;")
    print("START TRANSACTION;")
    print()

    total = 0
    for fi, fp in enumerate(files):
        obs_time, rows = parse_file(fp)
        if obs_time is None or not rows:
            continue

        for (elev, zonal, merid, zonal_err, merid_err) in rows:
            print(f"INSERT IGNORE INTO wind_lidar (instrument_id, obs_time, altitude_km, "
                  f"zonal_wind, meridional_wind, zonal_error, meridional_error) VALUES ("
                  f"{PROFILE_ID}, {to_sql(obs_time)}, {elev:.2f}, "
                  f"{to_sql(zonal)}, {to_sql(merid)}, {to_sql(zonal_err)}, {to_sql(merid_err)});")

            total += 1

        if (fi + 1) % 100 == 0:
            print(f"-- [{fi+1}/{len(files)}] {os.path.basename(fp)} ({total} rows so far)", file=sys.stderr)

    print()
    print("COMMIT;")
    print(f"\n-- Total rows: {total}", file=sys.stderr)


if __name__ == '__main__':
    main()
