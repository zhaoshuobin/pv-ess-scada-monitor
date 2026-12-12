"""Unit tests for IoT sensor data cleaning and normalization pipeline."""

from __future__ import annotations

from pathlib import Path

from backend.database import get_connection, init_db
from pipeline.cleaner import DataCleaner, bootstrap_station_data
from pipeline.simulator import generate_batch_records, write_raw_jsonl


def _valid_sample(**overrides) -> dict:
    base = {
        "record_uid": "INV-A01-20260415120000",
        "device_id": "INV-A01",
        "ts": "2026-04-15T12:00:00+08:00",
        "power_kw": 365.4,
        "energy_kwh": 91.35,
        "voltage_a": 382.1,
        "voltage_b": 381.4,
        "voltage_c": 382.8,
        "current_a": 556.2,
        "current_b": 554.8,
        "current_c": 557.1,
        "power_factor": 0.985,
        "frequency_hz": 50.01,
        "temperature_c": 46.2,
    }
    base.update(overrides)
    return base


def test_clean_record_normalizes_aliases_and_units():
    cleaner = DataCleaner()
    raw = {
        "frame_id": "INV-A02-ALIAS-1",
        "dev_id": "INV-A02",
        "report_time": "2026/04/15 12:15:00",
        "pwr": "410.5 kW",
        "kwh": "102.6",
        "Va": "384.2V",
        "Vb": "383.9V",
        "Vc": "384.5V",
        "Ia": "620.1A",
        "Ib": "619.5A",
        "Ic": "620.8A",
        "pf": "0.99",
        "freq": "50.02Hz",
        "module_temp": "48.6C",
    }
    cleaned, reason = cleaner.clean_record(raw)
    assert reason is None
    assert cleaned is not None
    assert cleaned.device_id == "INV-A02"
    assert cleaned.ts == "2026-04-15T12:15:00+08:00"
    assert cleaned.power_kw == 410.5
    assert cleaned.voltage_a == 384.2
    assert cleaned.temperature_c == 48.6


def test_clean_record_rejects_missing_fields():
    cleaner = DataCleaner()
    raw = _valid_sample()
    del raw["device_id"]
    cleaned, reason = cleaner.clean_record(raw)
    assert cleaned is None
    assert reason == "missing_field"


def test_clean_record_rejects_out_of_range_anomalies():
    cleaner = DataCleaner()
    # Negative energy
    cleaned, reason = cleaner.clean_record(_valid_sample(energy_kwh=-5.0))
    assert cleaned is None and reason == "out_of_range"

    # Voltage spike
    cleaned, reason = cleaner.clean_record(_valid_sample(voltage_a=980.0))
    assert cleaned is None and reason == "out_of_range"

    # Impossible frequency
    cleaned, reason = cleaner.clean_record(_valid_sample(frequency_hz=65.0))
    assert cleaned is None and reason == "out_of_range"


def test_clean_record_rejects_invalid_formats():
    cleaner = DataCleaner()
    cleaned, reason = cleaner.clean_record(_valid_sample(ts="INVALID_DATE"))
    assert cleaned is None and reason == "invalid_format"

    cleaned, reason = cleaner.clean_record(_valid_sample(power_kw="ERR_NaN"))
    assert cleaned is None and reason == "invalid_format"

    cleaned, reason = cleaner.clean_record(_valid_sample(device_id="UNKNOWN-99"))
    assert cleaned is None and reason == "invalid_format"


def test_ingest_deduplicates_and_generates_alarms(tmp_path: Path):
    db_path = tmp_path / "test_station.db"
    init_db(db_path)
    cleaner = DataCleaner()

    batch = [
        _valid_sample(record_uid="REC-1", temperature_c=72.5),  # valid + triggers critical temp alarm
        _valid_sample(record_uid="REC-1", temperature_c=72.5),  # duplicate in same batch
        _valid_sample(record_uid="REC-2", voltage_a=999.0),     # out of range
        {"record_uid": "REC-3", "ts": "2026-04-15T12:00:00+08:00"},  # missing field
    ]
    summary = cleaner.ingest_records(batch, source_name="unit_test", db_path=db_path)

    assert summary.total_records == 4
    assert summary.valid_records == 1
    assert summary.dropped_duplicate == 1
    assert summary.dropped_out_of_range == 1
    assert summary.dropped_missing_field == 1
    assert summary.alarms_generated == 1

    # Re-ingesting the same UID across batches should also be deduplicated
    summary2 = cleaner.ingest_records([_valid_sample(record_uid="REC-1")], source_name="dup_check", db_path=db_path)
    assert summary2.valid_records == 0
    assert summary2.dropped_duplicate == 1

    with get_connection(db_path) as conn:
        alarm_row = conn.execute("SELECT * FROM alarms WHERE device_id = 'INV-A01'").fetchone()
        assert alarm_row is not None
        assert alarm_row["level"] == "critical"
        assert alarm_row["status"] == "active"


def test_jsonl_file_ingestion_and_bootstrap(tmp_path: Path):
    db_path = tmp_path / "jsonl_station.db"
    jsonl_path = tmp_path / "raw_batch.jsonl"
    records = generate_batch_records(dirty_ratio=0.25)
    write_raw_jsonl(records, jsonl_path)

    cleaner = DataCleaner()
    summary = cleaner.ingest_jsonl_file(jsonl_path, db_path=db_path)
    assert summary.total_records == len(records)
    assert summary.valid_records == 12
    assert summary.valid_records < summary.total_records

    # Bootstrap on a fresh DB populates 7d + 24h data
    fresh_db = tmp_path / "bootstrap.db"
    boot = bootstrap_station_data(fresh_db)
    assert boot.valid_records > 500
