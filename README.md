# 🌬️ WindTest

Distributed wind data analysis pipeline — MySQL storage, Dask parallel processing, multi-instrument wind climatology.

## 📊 Data Sources

| Instrument  | Method                  | Altitude  | Rows    | Time Range |
|-------------|-------------------------|-----------|---------|------------|
| DCOI 557nm  | Optical interferometer  | ~97 km    | ~400    | 2024–2025  |
| DCOI 630nm  | Optical interferometer  | ~250 km   | ~400    | 2024–2025  |
| METR        | Meteor radar (39 MHz)   | 70–110 km | ~9,700  | 2024–2025  |
| LIDAR       | Na lidar (589 nm)       | 80–110 km | ~1,700  | 2024–2025  |

## 🏗️ Architecture

```
MySQL (zack-storage)          Dask Cluster               Output
┌─────────────────┐    ┌──────────────────────┐    ┌──────────┐
│  wind_metr      │───▶│  worker01 (4× 2GB)   │───▶│  CSV     │
│  wind_dcoi      │    │  worker02 (6× 2GB)   │    │  plots   │
│  wind_lidar     │    │  master (scheduler)  │    │  stats   │
│  instruments    │    └──────────────────────┘    └──────────┘
└─────────────────┘
       │                                           
  NFS share (/mnt/nfs) ◀────────────────────────────
```

## 📁 Structure

```
WindTest/
├── src/
│   ├── wind_climatology.py      Monthly-altitude wind climatology (Dask)
│   ├── init_winds.sql           Database schema + users + sample data
│   ├── load_dcoi.py             DCOI data importer
│   ├── load_metr.py             Meteor radar data importer
│   └── load_lidar.py            Na lidar data importer
├── data/                        (gitignored — raw data files)
└── docs/
```

## 🚀 Quick Start

### 1. Initialize database
```bash
sudo mysql < src/init_winds.sql
```

### 2. Load data
```bash
python3 src/load_metr.py <datadir> | mysql -h zack-storage -u zack Winds
python3 src/load_dcoi.py <datadir> | mysql -h zack-storage -u zack Winds
python3 src/load_lidar.py <datadir> | mysql -h zack-storage -u zack Winds
```

### 3. Start Dask cluster (on master, worker01, worker02)
```bash
# master
nohup dask-scheduler --host 192.168.1.61 --dashboard-address :8787 > /tmp/dask-scheduler.log 2>&1 &
# worker01
nohup dask-worker tcp://192.168.1.61:8786 --nworkers 4 --memory-limit 2GB > /tmp/dask-worker.log 2>&1 &
# worker02
nohup dask-worker tcp://192.168.1.61:8786 --nworkers 6 --memory-limit 2GB > /tmp/dask-worker.log 2>&1 &
```

### 4. Run analysis
```bash
python3 src/wind_climatology.py
```

### 5. Dashboard
Open http://192.168.1.61:8787 to watch workers in real-time.

## 📈 Analysis Pipeline

```
Month 1 ─┐
Month 2 ─┤                  ┌─────────────┐
Month 3 ─┼── 24 parallel ──▶│ Dask 10     │──▶ Monthly-altitude
  ...    │   MySQL queries   │ workers     │    wind climatology
Month 24─┘                  └─────────────┘
```

Each month is an independent MySQL query farmed to a Dask worker. Results aggregate into a complete monthly-altitude wind field — no intermediate files.

## 🧪 Phase Roadmap

| Phase | Status | Description |
|-------|--------|-------------|
| 1 — Foundation | ✅ | MySQL schema, data loading, Dask cluster |
| 2 — Climatology | 🔄 | Monthly wind profiles, multi-altitude averages |
| 3 — Cross-instrument | ⏳ | METR↔LIDAR comparison, bias analysis |
| 4 — Advanced | ⏳ | Anomaly detection, trend analysis, ML forecasting |
