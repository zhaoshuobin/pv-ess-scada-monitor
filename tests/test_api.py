"""Integration tests covering all 15 SCADA RESTful API endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "api_test_scada.db"
    monkeypatch.setenv("STATION_DB_PATH", str(db_path))
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def test_health_stations_and_overview_kpi(client: TestClient):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["data"]["registered_devices"] == 16
    assert health.json()["data"]["registered_stations"] == 2

    stns = client.get("/api/v1/stations")
    assert stns.status_code == 200
    assert stns.json()["data"]["total"] == 2

    kpi_all = client.get("/api/v1/overview/kpi")
    assert kpi_all.status_code == 200
    d = kpi_all.json()["data"]
    assert d["total_devices"] == 16
    assert 75.0 <= d["pr_pct"] <= 90.0
    assert d["avg_conversion_eff_pct"] > 95.0

    kpi_jn = client.get("/api/v1/overview/kpi?station_id=SD-JN-01")
    assert kpi_jn.status_code == 200
    assert kpi_jn.json()["data"]["total_devices"] == 10

    assert client.get("/api/v1/overview/kpi?station_id=NO-SUCH").status_code == 404


def test_power_trend_and_electrical_realtime(client: TestClient):
    res_24h = client.get("/api/v1/power/trend?range=24h&station_id=SD-JN-01")
    assert res_24h.status_code == 200
    assert len(res_24h.json()["data"]["points"]) >= 24

    res_7d = client.get("/api/v1/power/trend?range=7d")
    assert res_7d.status_code == 200
    assert len(res_7d.json()["data"]["points"]) >= 5

    res_dev = client.get("/api/v1/electrical/realtime?device_id=INV-JN-01&limit=10")
    assert res_dev.status_code == 200
    assert len(res_dev.json()["data"]["points"]) == 10

    assert client.get("/api/v1/electrical/realtime?device_id=NO-SUCH").status_code == 404


def test_devices_and_mppt_detail(client: TestClient):
    res = client.get("/api/v1/devices?station_id=SD-LY-02")
    assert res.status_code == 200
    assert res.json()["data"]["total"] == 6

    summary = client.get("/api/v1/devices/status-summary?station_id=SD-JN-01")
    assert summary.status_code == 200
    assert summary.json()["data"]["total"] == 10

    detail = client.get("/api/v1/devices/INV-JN-03")
    assert detail.status_code == 200
    payload = detail.json()["data"]
    assert payload["device"]["manufacturer"] == "华为数字能源"
    assert payload["mppt_diagnosis"] is not None
    assert len(payload["mppt_diagnosis"]["strings"]) == 4


def test_environment_pipeline_samples_and_csv_export(client: TestClient):
    env = client.get("/api/v1/environment/metrics?station_id=SD-JN-01")
    assert env.status_code == 200
    assert "irradiance_wm2" in env.json()["data"]

    samples = client.get("/api/v1/pipeline/samples?status=dropped&limit=10")
    assert samples.status_code == 200
    assert samples.json()["data"]["total"] >= 1
    assert samples.json()["data"]["items"][0]["status"] == "dropped"

    ingest = client.post("/api/v1/pipeline/ingest", json={"source_name": "pytest_replay", "dirty_ratio": 0.2})
    assert ingest.status_code == 200
    assert ingest.json()["data"]["valid_records"] == 16

    csv_res = client.get("/api/v1/reports/export?station_id=SD-JN-01")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "INV-JN-01" in csv_res.text


def test_alarms_work_order_ack(client: TestClient):
    alarms = client.get("/api/v1/alarms?status=active")
    assert alarms.status_code == 200
    items = alarms.json()["data"]["items"]
    assert len(items) >= 1
    assert items[0]["alarm_code"].startswith("E-")

    target_id = items[0]["alarm_id"]
    ack = client.post(
        f"/api/v1/alarms/{target_id}/ack",
        json={"operator": "运维值班员A", "resolution_note": "已派发运维班组现场紧固直流端子"},
    )
    assert ack.status_code == 200
    body = ack.json()["data"]
    assert body["status"] == "acknowledged"
    assert body["resolution_note"] == "已派发运维班组现场紧固直流端子"
