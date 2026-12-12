"""IoT sensor data cleaning, normalization, and SQLite ingestion module."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

from backend.database import get_connection, init_db
from pipeline.schema import (
    ALARM_THRESHOLDS,
    DEVICE_ID_SET,
    FIELD_ALIASES,
    METRIC_BOUNDS,
    STATION_DEVICES,
    CleanTelemetryRecord,
    PipelineRunSummary,
)
from pipeline.simulator import generate_batch_records

CN_TZ = timezone(timedelta(hours=8))
_NUM_UNIT_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(?:kW|kWh|V|A|Hz|C|℃|W/m2|m/s)?\s*$", re.IGNORECASE)


def _extract_field(raw: dict[str, Any], canonical: str) -> Any:
    """Look up a field using canonical name and known hardware vendor aliases."""
    for alias in FIELD_ALIASES.get(canonical, (canonical,)):
        if alias in raw and raw[alias] is not None and raw[alias] != "":
            return raw[alias]
    return None


def _parse_timestamp(value: Any) -> str | None:
    """Normalize ISO-8601, slash-separated datetime, or epoch timestamp to ISO-8601 (+08:00)."""
    if isinstance(value, (int, float)):
        try:
            dt = datetime.fromtimestamp(float(value), tz=CN_TZ)
            return dt.replace(microsecond=0).isoformat()
        except (ValueError, OSError, OverflowError):
            return None

    if not isinstance(value, str):
        return None

    text = value.strip()
    if not text:
        return None

    # ISO-8601 first
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CN_TZ)
        return dt.astimezone(CN_TZ).replace(microsecond=0).isoformat()
    except ValueError:
        pass

    for fmt in ("%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y%m%d%H%M%S"):
        try:
            dt = datetime.strptime(text, fmt).replace(tzinfo=CN_TZ)
            return dt.isoformat()
        except ValueError:
            continue
    return None


def _parse_float(value: Any) -> float | None:
    """Parse numeric values including strings with trailing engineering units."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        if val != val:  # NaN check
            return None
        return val
    if isinstance(value, str):
        match = _NUM_UNIT_RE.match(value)
        if match:
            return float(match.group(1))
    return None


class DataCleaner:
    """Validates, normalizes, deduplicates, and persists IoT sensor logs."""

    def clean_record(self, raw: dict[str, Any]) -> tuple[CleanTelemetryRecord | None, str | None]:
        """Clean a single raw record.

        Returns:
            (CleanTelemetryRecord, None) if valid, or (None, drop_reason) where
            drop_reason is one of: 'missing_field', 'invalid_format', 'out_of_range'.
        """
        if not isinstance(raw, dict):
            return None, "invalid_format"

        device_id = _extract_field(raw, "device_id")
        raw_ts = _extract_field(raw, "ts")
        if not device_id or raw_ts is None:
            return None, "missing_field"

        device_id = str(device_id).strip()
        if device_id not in DEVICE_ID_SET:
            return None, "invalid_format"

        ts = _parse_timestamp(raw_ts)
        if ts is None:
            return None, "invalid_format"

        required_numeric = (
            "power_kw",
            "energy_kwh",
            "voltage_a",
            "voltage_b",
            "voltage_c",
            "current_a",
            "current_b",
            "current_c",
            "power_factor",
            "frequency_hz",
            "temperature_c",
        )
        parsed: dict[str, float | None] = {}
        for field in required_numeric:
            val_raw = _extract_field(raw, field)
            if val_raw is None:
                return None, "missing_field"
            val = _parse_float(val_raw)
            if val is None:
                return None, "invalid_format"
            low, high = METRIC_BOUNDS[field]
            if not (low <= val <= high):
                return None, "out_of_range"
            parsed[field] = round(val, 3)

        for opt_field in ("irradiance_wm2", "wind_speed_ms"):
            opt_raw = _extract_field(raw, opt_field)
            if opt_raw is None:
                parsed[opt_field] = None
            else:
                val = _parse_float(opt_raw)
                if val is None:
                    return None, "invalid_format"
                low, high = METRIC_BOUNDS[opt_field]
                if not (low <= val <= high):
                    return None, "out_of_range"
                parsed[opt_field] = round(val, 2)

        raw_uid = _extract_field(raw, "record_uid")
        if raw_uid:
            record_uid = str(raw_uid).strip()
        else:
            digest = hashlib.sha1(f"{device_id}|{ts}".encode("utf-8")).hexdigest()[:16]
            record_uid = f"{device_id}-{digest}"

        return (
            CleanTelemetryRecord(
                record_uid=record_uid,
                device_id=device_id,
                ts=ts,
                power_kw=float(parsed["power_kw"]),
                energy_kwh=float(parsed["energy_kwh"]),
                voltage_a=float(parsed["voltage_a"]),
                voltage_b=float(parsed["voltage_b"]),
                voltage_c=float(parsed["voltage_c"]),
                current_a=float(parsed["current_a"]),
                current_b=float(parsed["current_b"]),
                current_c=float(parsed["current_c"]),
                power_factor=float(parsed["power_factor"]),
                frequency_hz=float(parsed["frequency_hz"]),
                temperature_c=float(parsed["temperature_c"]),
                irradiance_wm2=parsed["irradiance_wm2"],
                wind_speed_ms=parsed["wind_speed_ms"],
            ),
            None,
        )

    @staticmethod
    def seed_devices(conn: sqlite3.Connection, now_iso: str | None = None) -> None:
        """Ensure all canonical station devices exist in the devices table."""
        ts = now_iso or datetime.now(CN_TZ).replace(microsecond=0).isoformat()
        conn.executemany(
            """
            INSERT OR IGNORE INTO devices
                (device_id, name, device_type, zone, rated_power_kw, status, last_seen)
            VALUES (?, ?, ?, ?, ?, 'online', ?)
            """,
            [
                (d["device_id"], d["name"], d["device_type"], d["zone"], d["rated_power_kw"], ts)
                for d in STATION_DEVICES
            ],
        )

    def _evaluate_alarms(self, conn: sqlite3.Connection, rec: CleanTelemetryRecord) -> tuple[str, int]:
        """Evaluate operational thresholds and create active alarms without duplicates."""
        triggered: list[tuple[str, str, str, float, float]] = []
        if rec.device_id != "MET-01":
            if rec.voltage_a > ALARM_THRESHOLDS["voltage_high"]["limit"]:
                rule = ALARM_THRESHOLDS["voltage_high"]
                triggered.append((rule["level"], rule["metric"], f"{rule['msg']} ({rec.voltage_a}V)", rec.voltage_a, rule["limit"]))
            elif 0 < rec.voltage_a < ALARM_THRESHOLDS["voltage_low"]["limit"]:
                rule = ALARM_THRESHOLDS["voltage_low"]
                triggered.append((rule["level"], rule["metric"], f"{rule['msg']} ({rec.voltage_a}V)", rec.voltage_a, rule["limit"]))
            if rec.temperature_c > ALARM_THRESHOLDS["temperature_high"]["limit"]:
                rule = ALARM_THRESHOLDS["temperature_high"]
                triggered.append((rule["level"], rule["metric"], f"{rule['msg']} ({rec.temperature_c}℃)", rec.temperature_c, rule["limit"]))
            if rec.power_factor < ALARM_THRESHOLDS["power_factor_low"]["limit"]:
                rule = ALARM_THRESHOLDS["power_factor_low"]
                triggered.append((rule["level"], rule["metric"], f"{rule['msg']} ({rec.power_factor})", rec.power_factor, rule["limit"]))

        new_alarms = 0
        highest_status = "online"
        for level, metric, message, value, threshold in triggered:
            if level == "critical":
                highest_status = "fault"
            elif highest_status != "fault":
                highest_status = "warning"

            exists = conn.execute(
                """
                SELECT 1 FROM alarms
                WHERE device_id = ? AND metric = ? AND status = 'active'
                LIMIT 1
                """,
                (rec.device_id, metric),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO alarms (device_id, level, metric, message, value, threshold, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'active', ?)
                    """,
                    (rec.device_id, level, metric, message, value, threshold, rec.ts),
                )
                new_alarms += 1

        return highest_status, new_alarms

    def ingest_records(
        self,
        records: Iterable[dict[str, Any]],
        source_name: str = "sensor_stream",
        db_path: Path | None = None,
    ) -> PipelineRunSummary:
        """Clean and persist a batch of raw records into SQLite."""
        init_db(db_path)
        started_at = datetime.now(CN_TZ).replace(microsecond=0).isoformat()
        summary = PipelineRunSummary(started_at=started_at, source_name=source_name)
        seen_uids: set[str] = set()

        with get_connection(db_path) as conn:
            self.seed_devices(conn, started_at)

            for raw in records:
                summary.total_records += 1
                cleaned, reason = self.clean_record(raw)
                if cleaned is None:
                    if reason == "missing_field":
                        summary.dropped_missing_field += 1
                    elif reason == "out_of_range":
                        summary.dropped_out_of_range += 1
                    else:
                        summary.dropped_invalid_format += 1
                    continue

                if cleaned.record_uid in seen_uids:
                    summary.dropped_duplicate += 1
                    continue
                seen_uids.add(cleaned.record_uid)

                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO telemetry (
                        record_uid, device_id, ts, power_kw, energy_kwh,
                        voltage_a, voltage_b, voltage_c,
                        current_a, current_b, current_c,
                        power_factor, frequency_hz, temperature_c,
                        irradiance_wm2, wind_speed_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cleaned.record_uid,
                        cleaned.device_id,
                        cleaned.ts,
                        cleaned.power_kw,
                        cleaned.energy_kwh,
                        cleaned.voltage_a,
                        cleaned.voltage_b,
                        cleaned.voltage_c,
                        cleaned.current_a,
                        cleaned.current_b,
                        cleaned.current_c,
                        cleaned.power_factor,
                        cleaned.frequency_hz,
                        cleaned.temperature_c,
                        cleaned.irradiance_wm2,
                        cleaned.wind_speed_ms,
                    ),
                )
                if cur.rowcount == 0:
                    summary.dropped_duplicate += 1
                    continue

                summary.valid_records += 1
                dev_status, created_alarms = self._evaluate_alarms(conn, cleaned)
                summary.alarms_generated += created_alarms

                conn.execute(
                    """
                    UPDATE devices
                    SET status = ?, last_seen = CASE WHEN last_seen < ? THEN ? ELSE last_seen END
                    WHERE device_id = ?
                    """,
                    (dev_status, cleaned.ts, cleaned.ts, cleaned.device_id),
                )

            conn.execute(
                """
                INSERT INTO pipeline_runs (
                    started_at, source_name, total_records, valid_records,
                    dropped_missing_field, dropped_out_of_range,
                    dropped_duplicate, dropped_invalid_format
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary.started_at,
                    summary.source_name,
                    summary.total_records,
                    summary.valid_records,
                    summary.dropped_missing_field,
                    summary.dropped_out_of_range,
                    summary.dropped_duplicate,
                    summary.dropped_invalid_format,
                ),
            )

        return summary

    def ingest_jsonl_file(self, file_path: Path, db_path: Path | None = None) -> PipelineRunSummary:
        """Read raw sensor JSONL file and ingest all lines."""
        raw_items: list[dict[str, Any]] = []
        with file_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    raw_items.append(json.loads(stripped))
                except json.JSONDecodeError:
                    raw_items.append({"__corrupted__": stripped})  # counted as invalid_format
        return self.ingest_records(raw_items, source_name=file_path.name, db_path=db_path)


def bootstrap_station_data(db_path: Path | None = None) -> PipelineRunSummary:
    """Populate realistic 7-day + 24-hour historical telemetry if the database is empty."""
    import random

    init_db(db_path)
    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
        if count > 0:
            return PipelineRunSummary(
                started_at=datetime.now(CN_TZ).replace(microsecond=0).isoformat(),
                source_name="bootstrap_skipped",
            )

    cleaner = DataCleaner()
    rng = random.Random(202604)
    now = datetime.now(CN_TZ).replace(second=0, microsecond=0)
    # Align to 15-minute boundary
    now = now - timedelta(minutes=now.minute % 15)

    all_records: list[dict[str, Any]] = []
    # Days -6 to -2: 2-hour sampling (fast & rich 7d chart)
    for day_offset in range(6, 1, -1):
        day_start = (now - timedelta(days=day_offset)).replace(hour=6, minute=0)
        for step in range(0, 8):
            ts = day_start + timedelta(hours=step * 2)
            all_records.extend(generate_batch_records(ts, interval_minutes=120, dirty_ratio=0.08, rng=rng))

    # Last 24 hours: 30-minute sampling for smooth 24h trend & electrical curves
    for step in range(48, -1, -1):
        ts = now - timedelta(minutes=step * 30)
        all_records.extend(generate_batch_records(ts, interval_minutes=30, dirty_ratio=0.10, rng=rng))

    summary = cleaner.ingest_records(all_records, source_name="bootstrap_7d_history", db_path=db_path)

    # Mark one combiner offline for realistic status distribution diversity
    with get_connection(db_path) as conn:
        conn.execute("UPDATE devices SET status = 'offline' WHERE device_id = 'CMB-A02'")

    return summary
