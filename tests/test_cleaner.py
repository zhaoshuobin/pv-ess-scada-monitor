"""Unit tests for the industrial SCADA IoT sensor data cleaning pipeline."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from backend.database import get_connection, init_db
from pipeline.cleaner import DataCleaner, bootstrap_station_data
from pipeline.simulator import CN_TZ, generate_batch_records, write_raw_jsonl


def _valid_sample(**overrides) -> dict:
    base = {
        "record_uid": "INV-JN-01-20261212120000",
        "device_id": "INV-JN-01",
        "ts": "2026-12-12T12:00:00+08:00",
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
        "dc_voltage_v": 715.2,
        "dc_current_a": 519.0,
        "conversion_eff_pct": 98.4,
        "mppt_strings": [13.2, 13.1, 13.3, 13.0],
    }
    base.update(overrides)
    return base


def test_clean_record_normalizes_aliases_and_units():
    cleaner = DataCleaner()
    raw = {
        "frame_id": "INV-JN-02-ALIAS-1",
        "dev_id": "INV-JN-02",
        "report_time": "2026/12/12 12:15:00",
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
        "v_dc": "728.5V",
        "i_dc": "572.1A",
        "eff": "98.5%",
    }
    cleaned, reason = cleaner.clean_record(raw)
    assert reason is None
    assert cleaned is not None
    assert cleaned.device_id == "INV-JN-02"
    assert cleaned.ts == "2026-12-12T12:15:00+08:00"
    assert cleaned.power_kw == 410.5
    assert cleaned.dc_voltage_v == 728.5
    assert cleaned.conversion_eff_pct == 98.5


def test_clean_record_rejects_missing_out_of_range_and_invalid():
    cleaner = DataCleaner()

    raw_miss = _valid_sample()
    del raw_miss["device_id"]
    assert cleaner.clean_record(raw_miss) == (None, "missing_field")

    assert cleaner.clean_record(_valid_sample(energy_kwh=-5.0)) == (None, "out_of_range")
    assert cleaner.clean_record(_valid_sample(voltage_a=980.0)) == (None, "out_of_range")
    assert cleaner.clean_record(_valid_sample(frequency_hz=65.0)) == (None, "out_of_range")

    assert cleaner.clean_record(_valid_sample(ts="INVALID_DATE")) == (None, "invalid_format")
    assert cleaner.clean_record(_valid_sample(power_kw="Modbus_CRC_ERR")) == (None, "invalid_format")
    assert cleaner.clean_record(_valid_sample(device_id="UNKNOWN-99")) == (None, "invalid_format")


def test_nighttime_physics_zero_irradiance():
    night = datetime(2026, 12, 12, 21, 0, 0, tzinfo=CN_TZ)
    batch = generate_batch_records(timestamp=night, dirty_ratio=0.0)
    weather = [r for r in batch if r.get("device_id") == "MET-JN-01"][0]
    assert weather["irradiance_wm2"] == 0.0
    pv = [r for r in batch if (r.get("device_id") or r.get("dev_id")) == "INV-JN-02"][0]
    assert pv["power_kw"] == 0.0


def test_ingest_deduplicates_records_audit_samples_and_mppt_alarm(tmp_path: Path):
    db_path = tmp_path / "test_scada.db"
    init_db(db_path)
    cleaner = DataCleaner()

    batch = [
        _valid_sample(record_uid="REC-1", temperature_c=70.5, mppt_strings=[14.0, 14.1, 13.9, 9.8]),
        _valid_sample(record_uid="REC-1", temperature_c=70.5),
        _valid_sample(record_uid="REC-2", voltage_a=999.0),
        {"record_uid": "REC-3", "ts": "2026-12-12T12:00:00+08:00"},
    ]
    summary = cleaner.ingest_records(batch, source_name="unit_test", db_path=db_path)

    assert summary.total_records == 4
    assert summary.valid_records == 1
    assert summary.dropped_duplicate == 1
    assert summary.dropped_out_of_range == 1
    assert summary.dropped_missing_field == 1
    assert summary.alarms_generated == 2  # temp critical + mppt dispersion warning

    with get_connection(db_path) as conn:
        codes = {r["alarm_code"] for r in conn.execute("SELECT alarm_code FROM alarms").fetchall()}
        assert "E-INV-019" in codes
        assert "E-INV-042" in codes
        sample_cnt = conn.execute("SELECT COUNT(*) FROM raw_log_samples").fetchone()[0]
        assert sample_cnt >= 3


def test_jsonl_file_ingestion_and_bootstrap(tmp_path: Path):
    db_path = tmp_path / "jsonl_scada.db"
    jsonl_path = tmp_path / "raw_batch.jsonl"
    records = generate_batch_records(dirty_ratio=0.25)
    write_raw_jsonl(records, jsonl_path)

    cleaner = DataCleaner()
    summary = cleaner.ingest_jsonl_file(jsonl_path, db_path=db_path)
    assert summary.total_records == len(records)
    assert summary.valid_records == 16

    fresh_db = tmp_path / "bootstrap.db"
    boot = bootstrap_station_data(fresh_db)
    assert boot.valid_records > 800
