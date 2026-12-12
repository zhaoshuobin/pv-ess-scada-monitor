"""Integration tests covering all 12 RESTful API endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "api_test_station.db"
    monkeypatch.setenv("STATION_DB_PATH", str(db_path))
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_overview_kpi(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "healthy"
    assert body["data"]["registered_devices"] == 12
    assert body["data"]["telemetry_records"] > 500

    kpi = client.get("/api/v1/overview/kpi")
    assert kpi.status_code == 200
    data = kpi.json()["data"]
    assert data["total_devices"] == 12
    assert data["rated_power_kw"] > 0
    assert data["total_energy_mwh"] > 0
    assert 0 <= data["online_rate_pct"] <= 100


def test_power_trend_and_electrical_realtime(client: TestClient):
    res_24h = client.get("/api/v1/power/trend?range=24h")
    assert res_24h.status_code == 200
    assert len(res_24h.json()["data"]["points"]) >= 24

    res_7d = client.get("/api/v1/power/trend?range=7d")
    assert res_7d.status_code == 200
    assert len(res_7d.json()["data"]["points"]) >= 5

    res_all = client.get("/api/v1/electrical/realtime?limit=16")
    assert res_all.status_code == 200
    assert res_all.json()["data"]["device_id"] == "ALL"
    assert len(res_all.json()["data"]["points"]) == 16

    res_dev = client.get("/api/v1/electrical/realtime?device_id=INV-A01&limit=10")
    assert res_dev.status_code == 200
    assert res_dev.json()["data"]["device_id"] == "INV-A01"
    assert len(res_dev.json()["data"]["points"]) == 10

    res_404 = client.get("/api/v1/electrical/realtime?device_id=NO-SUCH-DEV")
    assert res_404.status_code == 404


def test_devices_endpoints(client: TestClient):
    res = client.get("/api/v1/devices")
    assert res.status_code == 200
    assert res.json()["data"]["total"] == 12

    inv = client.get("/api/v1/devices?device_type=inverter")
    assert inv.status_code == 200
    assert inv.json()["data"]["total"] == 6

    summary = client.get("/api/v1/devices/status-summary")
    assert summary.status_code == 200
    assert summary.json()["data"]["total"] == 12

    detail = client.get("/api/v1/devices/INV-A01")
    assert detail.status_code == 200
    assert detail.json()["data"]["device"]["device_id"] == "INV-A01"
    assert len(detail.json()["data"]["history"]) > 0

    missing = client.get("/api/v1/devices/INVALID-ID")
    assert missing.status_code == 404


def test_environment_and_pipeline_endpoints(client: TestClient):
    env = client.get("/api/v1/environment/metrics")
    assert env.status_code == 200
    env_data = env.json()["data"]
    assert "irradiance_wm2" in env_data
    assert "wind_speed_ms" in env_data

    stats_before = client.get("/api/v1/pipeline/stats").json()["data"]
    assert stats_before["total_runs"] >= 1
    assert 0 < stats_before["pass_rate_pct"] <= 100

    ingest = client.post(
        "/api/v1/pipeline/ingest",
        json={"source_name": "pytest_gateway", "dirty_ratio": 0.25},
    )
    assert ingest.status_code == 200
    ing_data = ingest.json()["data"]
    assert ing_data["valid_records"] == 12
    assert ing_data["total_records"] > 12

    stats_after = client.get("/api/v1/pipeline/stats").json()["data"]
    assert stats_after["total_runs"] == stats_before["total_runs"] + 1


def test_alarms_list_and_ack(client: TestClient):
    # Inject a guaranteed high-temperature record to ensure an active alarm exists
    ingest = client.post(
        "/api/v1/pipeline/ingest",
        json={
            "source_name": "alarm_trigger_test",
            "records": [
                {
                    "record_uid": "INV-A03-ALARM-TEST-1",
                    "device_id": "INV-A03",
                    "ts": "2026-12-12T20:50:00+08:00",
                    "power_kw": 320.0,
                    "energy_kwh": 80.0,
                    "voltage_a": 382.0,
                    "voltage_b": 381.0,
                    "voltage_c": 383.0,
                    "current_a": 480.0,
                    "current_b": 479.0,
                    "current_c": 481.0,
                    "power_factor": 0.98,
                    "frequency_hz": 50.0,
                    "temperature_c": 75.5,
                }
            ],
        },
    )
    assert ingest.status_code == 200

    alarms = client.get("/api/v1/alarms?status=active")
    assert alarms.status_code == 200
    items = alarms.json()["data"]["items"]
    assert len(items) >= 1

    target_id = items[0]["alarm_id"]
    ack = client.post(f"/api/v1/alarms/{target_id}/ack", json={"operator": "赵烁斌"})
    assert ack.status_code == 200
    assert ack.json()["data"]["status"] == "acknowledged"
    assert ack.json()["data"]["acknowledged_by"] == "赵烁斌"

    ack_404 = client.post("/api/v1/alarms/999999/ack")
    assert ack_404.status_code == 404
