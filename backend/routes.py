"""RESTful API routes (12 endpoints) for the New Energy Station Monitoring System."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.database import get_connection
from pipeline.cleaner import DataCleaner
from pipeline.simulator import generate_batch_records

CN_TZ = timezone(timedelta(hours=8))

router = APIRouter(prefix="/api/v1", tags=["Station Monitor API"])


def _ok(data: Any, message: str = "ok") -> dict[str, Any]:
    return {"code": 0, "message": message, "data": data}


class AlarmAckRequest(BaseModel):
    operator: str = Field(default="运维值班员", max_length=64)


class IngestRequest(BaseModel):
    records: list[dict[str, Any]] | None = None
    dirty_ratio: float = Field(default=0.12, ge=0.0, le=0.5)
    source_name: str = Field(default="realtime_gateway", max_length=64)


@router.get("/health", summary="服务健康检查与最新数据时间")
def get_health() -> dict[str, Any]:
    with get_connection() as conn:
        latest = conn.execute("SELECT MAX(ts) AS latest_ts, COUNT(*) AS total_rows FROM telemetry").fetchone()
        dev_cnt = conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    return _ok(
        {
            "status": "healthy",
            "server_time": datetime.now(CN_TZ).replace(microsecond=0).isoformat(),
            "latest_telemetry_ts": latest["latest_ts"],
            "telemetry_records": latest["total_rows"],
            "registered_devices": dev_cnt,
        }
    )


@router.get("/overview/kpi", summary="电站核心 KPI 汇总")
def get_overview_kpi() -> dict[str, Any]:
    with get_connection() as conn:
        latest_ts_row = conn.execute("SELECT MAX(ts) AS ts FROM telemetry").fetchone()
        latest_ts = latest_ts_row["ts"] if latest_ts_row else None

        today_prefix = (latest_ts or datetime.now(CN_TZ).isoformat())[:10]

        # Latest instantaneous power across all devices (taking each device's latest record)
        latest_power_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(t.power_kw), 0.0) AS current_power_kw,
                COALESCE(AVG(t.power_factor), 0.98) AS avg_power_factor,
                COALESCE(AVG(t.frequency_hz), 50.0) AS avg_frequency_hz
            FROM telemetry t
            INNER JOIN (
                SELECT device_id, MAX(ts) AS max_ts
                FROM telemetry
                GROUP BY device_id
            ) latest ON t.device_id = latest.device_id AND t.ts = latest.max_ts
            WHERE t.device_id != 'MET-01'
            """
        ).fetchone()

        today_energy = conn.execute(
            "SELECT COALESCE(SUM(energy_kwh), 0.0) FROM telemetry WHERE substr(ts, 1, 10) = ?",
            (today_prefix,),
        ).fetchone()[0]

        total_energy_kwh = conn.execute("SELECT COALESCE(SUM(energy_kwh), 0.0) FROM telemetry").fetchone()[0]

        rated_power_kw = conn.execute("SELECT COALESCE(SUM(rated_power_kw), 1.0) FROM devices").fetchone()[0]

        dev_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_devices,
                SUM(CASE WHEN status != 'offline' THEN 1 ELSE 0 END) AS online_devices
            FROM devices
            """
        ).fetchone()

        active_alarms = conn.execute("SELECT COUNT(*) FROM alarms WHERE status = 'active'").fetchone()[0]

    total_devices = dev_stats["total_devices"] or 1
    online_devices = dev_stats["online_devices"] or 0
    current_power_kw = round(float(latest_power_row["current_power_kw"]), 2)
    rated_power_kw = float(rated_power_kw) or 1.0
    utilization_pct = round(min(100.0, (current_power_kw / rated_power_kw) * 100.0), 2)
    equivalent_hours = round(float(today_energy) / rated_power_kw, 2)
    # 0.785 kg CO2 saved per kWh generated
    co2_reduced_tons = round((float(total_energy_kwh) * 0.785) / 1000.0, 2)

    return _ok(
        {
            "station_name": "山东鸣一新能源综合示范电站",
            "updated_at": latest_ts,
            "today_energy_kwh": round(float(today_energy), 2),
            "total_energy_mwh": round(float(total_energy_kwh) / 1000.0, 3),
            "current_power_kw": current_power_kw,
            "rated_power_kw": round(rated_power_kw, 1),
            "utilization_pct": utilization_pct,
            "equivalent_hours": equivalent_hours,
            "online_rate_pct": round((online_devices / total_devices) * 100.0, 1),
            "online_devices": online_devices,
            "total_devices": total_devices,
            "active_alarms": active_alarms,
            "avg_power_factor": round(float(latest_power_row["avg_power_factor"]), 3),
            "avg_frequency_hz": round(float(latest_power_row["avg_frequency_hz"]), 2),
            "co2_reduced_tons": co2_reduced_tons,
        }
    )


@router.get("/power/trend", summary="发电量与实时功率趋势")
def get_power_trend(
    range: str = Query(default="24h", pattern="^(24h|7d)$"),
) -> dict[str, Any]:
    with get_connection() as conn:
        if range == "24h":
            rows = conn.execute(
                """
                SELECT
                    substr(ts, 12, 5) AS label,
                    ts,
                    ROUND(SUM(power_kw), 2) AS total_power_kw,
                    ROUND(SUM(energy_kwh), 2) AS total_energy_kwh
                FROM telemetry
                WHERE device_id != 'MET-01'
                GROUP BY ts
                ORDER BY ts DESC
                LIMIT 48
                """
            ).fetchall()
            points = [dict(r) for r in reversed(rows)]
        else:
            rows = conn.execute(
                """
                SELECT
                    substr(ts, 1, 10) AS label,
                    ROUND(AVG(step_power), 2) AS total_power_kw,
                    ROUND(SUM(step_energy), 2) AS total_energy_kwh
                FROM (
                    SELECT ts, SUM(power_kw) AS step_power, SUM(energy_kwh) AS step_energy
                    FROM telemetry
                    WHERE device_id != 'MET-01'
                    GROUP BY ts
                )
                GROUP BY substr(ts, 1, 10)
                ORDER BY label DESC
                LIMIT 7
                """
            ).fetchall()
            points = [dict(r) for r in reversed(rows)]

    return _ok({"range": range, "points": points})


@router.get("/electrical/realtime", summary="三相电压与电流实时波动曲线")
def get_electrical_realtime(
    device_id: str | None = Query(default=None, description="可选设备编号，为空时汇总全站均值"),
    limit: int = Query(default=24, ge=5, le=96),
) -> dict[str, Any]:
    with get_connection() as conn:
        if device_id:
            dev = conn.execute("SELECT device_id, name FROM devices WHERE device_id = ?", (device_id,)).fetchone()
            if not dev:
                raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found")
            rows = conn.execute(
                """
                SELECT
                    substr(ts, 12, 5) AS label,
                    ts,
                    ROUND(voltage_a, 2) AS voltage_a,
                    ROUND(voltage_b, 2) AS voltage_b,
                    ROUND(voltage_c, 2) AS voltage_c,
                    ROUND(current_a, 2) AS current_a,
                    ROUND(current_b, 2) AS current_b,
                    ROUND(current_c, 2) AS current_c
                FROM telemetry
                WHERE device_id = ?
                ORDER BY ts DESC
                LIMIT ?
                """,
                (device_id, limit),
            ).fetchall()
            scope = dev["name"]
        else:
            rows = conn.execute(
                """
                SELECT
                    substr(ts, 12, 5) AS label,
                    ts,
                    ROUND(AVG(voltage_a), 2) AS voltage_a,
                    ROUND(AVG(voltage_b), 2) AS voltage_b,
                    ROUND(AVG(voltage_c), 2) AS voltage_c,
                    ROUND(SUM(current_a), 2) AS current_a,
                    ROUND(SUM(current_b), 2) AS current_b,
                    ROUND(SUM(current_c), 2) AS current_c
                FROM telemetry
                WHERE device_id != 'MET-01'
                GROUP BY ts
                ORDER BY ts DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            scope = "全站并网母线"

    return _ok({"device_id": device_id or "ALL", "scope": scope, "points": [dict(r) for r in reversed(rows)]})


@router.get("/devices", summary="设备台账与实时运行状态列表")
def get_devices(
    device_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
) -> dict[str, Any]:
    conditions: list[str] = []
    params: list[Any] = []
    if device_type:
        conditions.append("d.device_type = ?")
        params.append(device_type)
    if status:
        conditions.append("d.status = ?")
        params.append(status)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT
            d.device_id, d.name, d.device_type, d.zone, d.rated_power_kw, d.status, d.last_seen,
            COALESCE(t.power_kw, 0.0) AS power_kw,
            COALESCE(t.voltage_a, 0.0) AS voltage_a,
            COALESCE(t.current_a, 0.0) AS current_a,
            COALESCE(t.temperature_c, 0.0) AS temperature_c,
            COALESCE(t.power_factor, 0.0) AS power_factor
        FROM devices d
        LEFT JOIN (
            SELECT t1.*
            FROM telemetry t1
            INNER JOIN (
                SELECT device_id, MAX(ts) AS max_ts FROM telemetry GROUP BY device_id
            ) latest ON t1.device_id = latest.device_id AND t1.ts = latest.max_ts
        ) t ON d.device_id = t.device_id
        {where_clause}
        ORDER BY d.device_id ASC
    """
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return _ok({"total": len(rows), "items": [dict(r) for r in rows]})


@router.get("/devices/status-summary", summary="设备运行状态分布统计")
def get_device_status_summary() -> dict[str, Any]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM devices
            GROUP BY status
            """
        ).fetchall()
        type_rows = conn.execute(
            """
            SELECT device_type, COUNT(*) AS count
            FROM devices
            GROUP BY device_type
            """
        ).fetchall()

    counts = {"online": 0, "warning": 0, "fault": 0, "offline": 0}
    for r in rows:
        counts[r["status"]] = r["count"]

    return _ok(
        {
            "by_status": counts,
            "by_type": {r["device_type"]: r["count"] for r in type_rows},
            "total": sum(counts.values()),
        }
    )


@router.get("/devices/{device_id}", summary="单台设备实时遥测与历史趋势")
def get_device_detail(device_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        dev = conn.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        if not dev:
            raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found")

        history = conn.execute(
            """
            SELECT
                substr(ts, 12, 5) AS label, ts, power_kw, energy_kwh,
                voltage_a, voltage_b, voltage_c,
                current_a, current_b, current_c,
                power_factor, frequency_hz, temperature_c
            FROM telemetry
            WHERE device_id = ?
            ORDER BY ts DESC
            LIMIT 24
            """,
            (device_id,),
        ).fetchall()

        alarms = conn.execute(
            """
            SELECT alarm_id, level, metric, message, value, threshold, status, created_at
            FROM alarms
            WHERE device_id = ?
            ORDER BY created_at DESC
            LIMIT 10
            """,
            (device_id,),
        ).fetchall()

    latest = dict(history[0]) if history else None
    return _ok(
        {
            "device": dict(dev),
            "latest": latest,
            "history": [dict(r) for r in reversed(history)],
            "recent_alarms": [dict(a) for a in alarms],
        }
    )


@router.get("/environment/metrics", summary="气象站环境监测指标")
def get_environment_metrics() -> dict[str, Any]:
    with get_connection() as conn:
        latest = conn.execute(
            """
            SELECT ts, irradiance_wm2, temperature_c, wind_speed_ms
            FROM telemetry
            WHERE device_id = 'MET-01'
            ORDER BY ts DESC
            LIMIT 1
            """
        ).fetchone()

        avg_module_temp = conn.execute(
            """
            SELECT ROUND(AVG(t.temperature_c), 1) AS avg_temp
            FROM telemetry t
            INNER JOIN (
                SELECT device_id, MAX(ts) AS max_ts FROM telemetry GROUP BY device_id
            ) l ON t.device_id = l.device_id AND t.ts = l.max_ts
            WHERE t.device_id != 'MET-01'
            """
        ).fetchone()

    if not latest:
        return _ok(
            {
                "ts": None,
                "irradiance_wm2": 0.0,
                "ambient_temp_c": 0.0,
                "module_temp_c": 0.0,
                "wind_speed_ms": 0.0,
            }
        )

    return _ok(
        {
            "ts": latest["ts"],
            "irradiance_wm2": round(float(latest["irradiance_wm2"] or 0.0), 1),
            "ambient_temp_c": round(float(latest["temperature_c"] or 0.0), 1),
            "module_temp_c": float(avg_module_temp["avg_temp"] or latest["temperature_c"] or 0.0),
            "wind_speed_ms": round(float(latest["wind_speed_ms"] or 0.0), 2),
        }
    )


@router.get("/alarms", summary="实时与历史告警列表")
def get_alarms(
    status: str | None = Query(default=None, pattern="^(active|acknowledged)$"),
    level: str | None = Query(default=None, pattern="^(info|warning|critical)$"),
    limit: int = Query(default=30, ge=1, le=200),
) -> dict[str, Any]:
    conditions: list[str] = []
    params: list[Any] = []
    if status:
        conditions.append("a.status = ?")
        params.append(status)
    if level:
        conditions.append("a.level = ?")
        params.append(level)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                a.alarm_id, a.device_id, d.name AS device_name, d.zone,
                a.level, a.metric, a.message, a.value, a.threshold,
                a.status, a.created_at, a.acknowledged_at, a.acknowledged_by
            FROM alarms a
            LEFT JOIN devices d ON a.device_id = d.device_id
            {where_clause}
            ORDER BY
                CASE WHEN a.status = 'active' THEN 0 ELSE 1 END,
                a.created_at DESC
            LIMIT ?
            """,
            params,
        ).fetchall()

    return _ok({"total": len(rows), "items": [dict(r) for r in rows]})


@router.post("/alarms/{alarm_id}/ack", summary="确认处理指定告警")
def acknowledge_alarm(alarm_id: int, payload: AlarmAckRequest | None = None) -> dict[str, Any]:
    operator = payload.operator if payload else "运维值班员"
    now_iso = datetime.now(CN_TZ).replace(microsecond=0).isoformat()

    with get_connection() as conn:
        row = conn.execute("SELECT * FROM alarms WHERE alarm_id = ?", (alarm_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Alarm {alarm_id} not found")

        conn.execute(
            """
            UPDATE alarms
            SET status = 'acknowledged', acknowledged_at = ?, acknowledged_by = ?
            WHERE alarm_id = ?
            """,
            (now_iso, operator, alarm_id),
        )

        # If no active alarms remain on this device and it's not offline, restore status to online
        remaining = conn.execute(
            "SELECT COUNT(*) FROM alarms WHERE device_id = ? AND status = 'active'",
            (row["device_id"],),
        ).fetchone()[0]
        if remaining == 0:
            conn.execute(
                "UPDATE devices SET status = 'online' WHERE device_id = ? AND status != 'offline'",
                (row["device_id"],),
            )

    return _ok(
        {
            "alarm_id": alarm_id,
            "status": "acknowledged",
            "acknowledged_at": now_iso,
            "acknowledged_by": operator,
        }
    )


@router.get("/pipeline/stats", summary="数据采集与清洗质量统计")
def get_pipeline_stats() -> dict[str, Any]:
    with get_connection() as conn:
        agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_runs,
                COALESCE(SUM(total_records), 0) AS total_records,
                COALESCE(SUM(valid_records), 0) AS valid_records,
                COALESCE(SUM(dropped_missing_field), 0) AS dropped_missing_field,
                COALESCE(SUM(dropped_out_of_range), 0) AS dropped_out_of_range,
                COALESCE(SUM(dropped_duplicate), 0) AS dropped_duplicate,
                COALESCE(SUM(dropped_invalid_format), 0) AS dropped_invalid_format
            FROM pipeline_runs
            """
        ).fetchone()
        recent = conn.execute(
            """
            SELECT run_id, started_at, source_name, total_records, valid_records,
                   dropped_missing_field, dropped_out_of_range, dropped_duplicate, dropped_invalid_format
            FROM pipeline_runs
            ORDER BY run_id DESC
            LIMIT 8
            """
        ).fetchall()

    total_records = agg["total_records"]
    valid_records = agg["valid_records"]
    pass_rate = round((valid_records / total_records) * 100.0, 2) if total_records > 0 else 100.0

    return _ok(
        {
            "total_runs": agg["total_runs"],
            "total_records": total_records,
            "valid_records": valid_records,
            "pass_rate_pct": pass_rate,
            "dropped_breakdown": {
                "missing_field": agg["dropped_missing_field"],
                "out_of_range": agg["dropped_out_of_range"],
                "duplicate": agg["dropped_duplicate"],
                "invalid_format": agg["dropped_invalid_format"],
            },
            "recent_runs": [dict(r) for r in recent],
        }
    )


@router.post("/pipeline/ingest", summary="触发传感器日志采集与清洗入库")
def trigger_pipeline_ingest(payload: IngestRequest | None = None) -> dict[str, Any]:
    req = payload or IngestRequest()
    cleaner = DataCleaner()

    if req.records is not None:
        raw_batch = req.records
    else:
        raw_batch = generate_batch_records(dirty_ratio=req.dirty_ratio)

    summary = cleaner.ingest_records(raw_batch, source_name=req.source_name)
    return _ok(
        {
            "source_name": summary.source_name,
            "started_at": summary.started_at,
            "total_records": summary.total_records,
            "valid_records": summary.valid_records,
            "pass_rate_pct": summary.pass_rate,
            "dropped": {
                "missing_field": summary.dropped_missing_field,
                "out_of_range": summary.dropped_out_of_range,
                "duplicate": summary.dropped_duplicate,
                "invalid_format": summary.dropped_invalid_format,
            },
            "alarms_generated": summary.alarms_generated,
        }
    )
