-- =============================================================================
-- Winds Database — Initialization
-- Date: 2026-08-09
-- Run: sudo mysql < init_winds.sql   (on zack-storage)
-- =============================================================================

CREATE DATABASE IF NOT EXISTS Winds;
USE Winds;

-- Cluster user (accessible from all tailnet nodes)
CREATE USER IF NOT EXISTS 'zack'@'100.64.0.%' IDENTIFIED BY 'your_password_here';
GRANT ALL PRIVILEGES ON Winds.* TO 'zack'@'100.64.0.%';
FLUSH PRIVILEGES;

-- ============================================================
-- instruments
-- ============================================================
CREATE TABLE instruments (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    station_code  VARCHAR(10) NOT NULL,
    station_name  VARCHAR(50),
    lat           DECIMAL(7,4),
    lon           DECIMAL(7,4),
    alt           INT COMMENT 'Station altitude in meters',
    instrument    VARCHAR(10) NOT NULL COMMENT 'DCOI, METR, LIDAR',
    profile       TEXT COMMENT 'Free description of station and instrument'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO instruments (station_code, station_name, lat, lon, alt, instrument, profile) VALUES
('OYUZH', 'Yuzhong Observatory', 35.9, 104.1, 1961, 'DCOI',  'DCOI 557nm, dual-channel optical interferometer, ~97km'),
('OYUZH', 'Yuzhong Observatory', 35.9, 104.1, 1961, 'DCOI',  'DCOI 630nm, dual-channel optical interferometer, ~250km'),
('OYUZH', 'Yuzhong Observatory', 35.6, 104.2, 1600, 'METR',  'Meteor radar, 39.0MHz, 24kW, 70-110km'),
('OYUZH', 'Yuzhong Observatory', 36.0, 104.2, 1965, 'LIDAR', 'Na lidar, 589nm, 30mJ, 80-110km');

-- ============================================================
-- wind_dcoi — 5-beam DCOI observation cycles
-- ============================================================
CREATE TABLE wind_dcoi (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    instrument_id INT NOT NULL,
    obs_time    DATETIME NOT NULL COMMENT 'UTC observation time (filename date + z_UT)',
    -- Zenith beam
    z_ut        FLOAT COMMENT 'UTC hour of zenith observation',
    z_wind      FLOAT COMMENT 'Vertical wind speed (m/s)',
    z_sigma     FLOAT COMMENT 'Vertical wind speed error (m/s)',
    -- East beam
    e_ut        FLOAT COMMENT 'UTC hour of eastward observation',
    e_wind      FLOAT COMMENT 'Eastward LOS wind speed (m/s)',
    e_sigma     FLOAT COMMENT 'Eastward wind error (m/s)',
    -- West beam
    w_ut        FLOAT COMMENT 'UTC hour of westward observation',
    w_wind      FLOAT COMMENT 'Westward LOS wind speed (m/s)',
    w_sigma     FLOAT COMMENT 'Westward wind error (m/s)',
    -- North beam
    n_ut        FLOAT COMMENT 'UTC hour of northward observation',
    n_wind      FLOAT COMMENT 'Northward LOS wind speed (m/s)',
    n_sigma     FLOAT COMMENT 'Northward wind error (m/s)',
    -- South beam
    s_ut        FLOAT COMMENT 'UTC hour of southward observation',
    s_wind      FLOAT COMMENT 'Southward LOS wind speed (m/s)',
    s_sigma     FLOAT COMMENT 'Southward wind error (m/s)',
    FOREIGN KEY (instrument_id) REFERENCES instruments(id),
    INDEX idx_instrument_time (instrument_id, obs_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- wind_metr — Meteor Radar altitude-resolved wind profiles
-- ============================================================
CREATE TABLE wind_metr (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    instrument_id   INT NOT NULL,
    obs_time        DATETIME NOT NULL COMMENT 'UTC observation time (filename date + Hour)',
    altitude_km     DECIMAL(5,1) NOT NULL COMMENT 'Altitude above sea level (km)',
    error_code      TINYINT COMMENT '0 = valid, 1 = invalid',
    zonal_wind      FLOAT COMMENT 'Zonal wind velocity (m/s)',
    meridional_wind FLOAT COMMENT 'Meridional wind velocity (m/s)',
    wind_error      FLOAT COMMENT 'Velocity error (m/s)',
    meteor_count    INT COMMENT 'Valid meteor count in this bin',
    snr             FLOAT COMMENT 'Signal-to-noise ratio (dB)',
    power           FLOAT COMMENT 'Received signal power (ADACU^2)',
    FOREIGN KEY (instrument_id) REFERENCES instruments(id),
    INDEX idx_instrument_alt_time (instrument_id, altitude_km, obs_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- wind_lidar — Na Lidar altitude-resolved wind profiles
-- ============================================================
CREATE TABLE wind_lidar (
    id                BIGINT AUTO_INCREMENT PRIMARY KEY,
    instrument_id     INT NOT NULL,
    obs_time          DATETIME NOT NULL COMMENT 'UTC observation time (from DataTime header)',
    altitude_km       DECIMAL(5,2) NOT NULL COMMENT 'Altitude (km)',
    zonal_wind        FLOAT COMMENT 'Zonal wind speed (m/s)',
    meridional_wind   FLOAT COMMENT 'Meridional wind speed (m/s)',
    zonal_error       FLOAT COMMENT 'Zonal wind error (m/s)',
    meridional_error  FLOAT COMMENT 'Meridional wind error (m/s)',
    FOREIGN KEY (instrument_id) REFERENCES instruments(id),
    INDEX idx_instrument_alt_time (instrument_id, altitude_km, obs_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
