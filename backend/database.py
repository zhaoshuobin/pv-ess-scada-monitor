"""SQLite database initialization and connection helpers for the SCADA station monitor."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "station_monitor.db"


def get_db_path() -> Path:
    """Resolve the active SQLite database path."""
    env_path = os.environ.get("STATION_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with Row factory and WAL mode enabled."""
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stations (
    station_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT NOT NULL,
    capacity_mw REAL NOT NULL,
    gateway_protocol TEXT NOT NULL,
    gateway_host TEXT NOT NULL,
    gateway_latency_ms INTEGER NOT NULL DEFAULT 18
);

CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    station_id TEXT NOT NULL,
    name TEXT NOT NULL,
    device_type TEXT NOT NULL,             -- inverter | combiner | storage | weather
    zone TEXT NOT NULL,
    manufacturer TEXT NOT NULL,
    model TEXT NOT NULL,
    serial_no TEXT NOT NULL,
    protocol TEXT NOT NULL,                -- Modbus-TCP | MQTT-JSON | IEC-104
    gateway_ip TEXT NOT NULL,
    comm_latency_ms INTEGER NOT NULL DEFAULT 18,
    rated_power_kw REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'online', -- online | warning | fault | offline
    last_seen TEXT NOT NULL,
    FOREIGN KEY (station_id) REFERENCES stations(station_id)
);

CREATE INDEX IF NOT EXISTS idx_devices_station ON devices(station_id);

CREATE TABLE IF NOT EXISTS telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_uid TEXT UNIQUE NOT NULL,
    device_id TEXT NOT NULL,
    ts TEXT NOT NULL,                      -- ISO-8601 UTC+8 timestamp
    power_kw REAL NOT NULL DEFAULT 0.0,
    energy_kwh REAL NOT NULL DEFAULT 0.0,
    voltage_a REAL NOT NULL DEFAULT 0.0,
    voltage_b REAL NOT NULL DEFAULT 0.0,
    voltage_c REAL NOT NULL DEFAULT 0.0,
    current_a REAL NOT NULL DEFAULT 0.0,
    current_b REAL NOT NULL DEFAULT 0.0,
    current_c REAL NOT NULL DEFAULT 0.0,
    power_factor REAL NOT NULL DEFAULT 0.98,
    frequency_hz REAL NOT NULL DEFAULT 50.0,
    temperature_c REAL NOT NULL DEFAULT 25.0,
    dc_voltage_v REAL NOT NULL DEFAULT 0.0,
    dc_current_a REAL NOT NULL DEFAULT 0.0,
    conversion_eff_pct REAL NOT NULL DEFAULT 0.0,
    mppt_strings_json TEXT DEFAULT NULL,
    soc_pct REAL DEFAULT NULL,
    charge_state TEXT DEFAULT NULL,        -- charging | discharging | standby
    irradiance_wm2 REAL DEFAULT NULL,
    wind_speed_ms REAL DEFAULT NULL,
    FOREIGN KEY (device_id) REFERENCES devices(device_id)
);

CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(ts);
CREATE INDEX IF NOT EXISTS idx_telemetry_device_ts ON telemetry(device_id, ts);

CREATE TABLE IF NOT EXISTS alarms (
    alarm_id INTEGER PRIMARY KEY AUTOINCREMENT,
    alarm_code TEXT NOT NULL,
    device_id TEXT NOT NULL,
    level TEXT NOT NULL,                   -- info | warning | critical
    metric TEXT NOT NULL,
    message TEXT NOT NULL,
    value REAL,
    threshold REAL,
    status TEXT NOT NULL DEFAULT 'active', -- active | acknowledged
    created_at TEXT NOT NULL,
    acknowledged_at TEXT DEFAULT NULL,
    acknowledged_by TEXT DEFAULT NULL,
    resolution_note TEXT DEFAULT NULL,
    FOREIGN KEY (device_id) REFERENCES devices(device_id)
);

CREATE INDEX IF NOT EXISTS idx_alarms_status_time ON alarms(status, created_at);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    source_name TEXT NOT NULL,
    total_records INTEGER NOT NULL DEFAULT 0,
    valid_records INTEGER NOT NULL DEFAULT 0,
    dropped_missing_field INTEGER NOT NULL DEFAULT 0,
    dropped_out_of_range INTEGER NOT NULL DEFAULT 0,
    dropped_duplicate INTEGER NOT NULL DEFAULT 0,
    dropped_invalid_format INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS raw_log_samples (
    sample_id INTEGER PRIMARY KEY AUTOINCREMENT,
    received_at TEXT NOT NULL,
    device_id TEXT,
    protocol TEXT NOT NULL,
    gateway_ip TEXT NOT NULL,
    status TEXT NOT NULL,                  -- accepted | dropped
    drop_reason TEXT DEFAULT NULL,
    raw_payload_json TEXT NOT NULL,
    cleaned_payload_json TEXT DEFAULT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_samples_status ON raw_log_samples(status, sample_id DESC);
"""


def init_db(db_path: Path | None = None) -> Path:
    """Initialize all SQLite tables and indexes."""
    target = db_path or get_db_path()
    with get_connection(target) as conn:
        conn.executescript(SCHEMA_SQL)
    return target
