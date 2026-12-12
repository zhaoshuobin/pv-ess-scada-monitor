"""Data schema, physical bounds, and station device registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# 山东新能源电站标准设备台账（12 台典型设备：光伏逆变器、汇流箱、储能变流器、气象站）
STATION_DEVICES: list[dict[str, Any]] = [
    {"device_id": "INV-A01", "name": "A区1号光伏逆变器", "device_type": "inverter", "zone": "A区光伏阵列", "rated_power_kw": 500.0},
    {"device_id": "INV-A02", "name": "A区2号光伏逆变器", "device_type": "inverter", "zone": "A区光伏阵列", "rated_power_kw": 500.0},
    {"device_id": "INV-A03", "name": "A区3号光伏逆变器", "device_type": "inverter", "zone": "A区光伏阵列", "rated_power_kw": 500.0},
    {"device_id": "INV-B01", "name": "B区1号光伏逆变器", "device_type": "inverter", "zone": "B区光伏阵列", "rated_power_kw": 500.0},
    {"device_id": "INV-B02", "name": "B区2号光伏逆变器", "device_type": "inverter", "zone": "B区光伏阵列", "rated_power_kw": 500.0},
    {"device_id": "INV-B03", "name": "B区3号光伏逆变器", "device_type": "inverter", "zone": "B区光伏阵列", "rated_power_kw": 500.0},
    {"device_id": "CMB-A01", "name": "A区1号智能汇流箱", "device_type": "combiner", "zone": "A区光伏阵列", "rated_power_kw": 300.0},
    {"device_id": "CMB-A02", "name": "A区2号智能汇流箱", "device_type": "combiner", "zone": "A区光伏阵列", "rated_power_kw": 300.0},
    {"device_id": "CMB-B01", "name": "B区1号智能汇流箱", "device_type": "combiner", "zone": "B区光伏阵列", "rated_power_kw": 300.0},
    {"device_id": "ESS-01", "name": "1号磷酸铁锂储能单元", "device_type": "storage", "zone": "储能站区", "rated_power_kw": 500.0},
    {"device_id": "ESS-02", "name": "2号磷酸铁锂储能单元", "device_type": "storage", "zone": "储能站区", "rated_power_kw": 500.0},
    {"device_id": "MET-01", "name": "电站综合环境气象站", "device_type": "weather", "zone": "气象监测区", "rated_power_kw": 0.0},
]

DEVICE_ID_SET = {d["device_id"] for d in STATION_DEVICES}

# 物理合理区间（超出即判定为传感器异常脏数据，予以过滤拦截）
METRIC_BOUNDS: dict[str, tuple[float, float]] = {
    "power_kw": (0.0, 650.0),
    "energy_kwh": (0.0, 1000.0),
    "voltage_a": (0.0, 480.0),
    "voltage_b": (0.0, 480.0),
    "voltage_c": (0.0, 480.0),
    "current_a": (0.0, 1200.0),
    "current_b": (0.0, 1200.0),
    "current_c": (0.0, 1200.0),
    "power_factor": (0.5, 1.0),
    "frequency_hz": (48.0, 52.0),
    "temperature_c": (-30.0, 110.0),
    "irradiance_wm2": (0.0, 1500.0),
    "wind_speed_ms": (0.0, 45.0),
}

# 运维告警阈值（合法数据但超出正常运行区，触发运维告警）
ALARM_THRESHOLDS: dict[str, dict[str, Any]] = {
    "voltage_high": {"metric": "voltage_a", "limit": 412.0, "level": "warning", "msg": "A相电网电压偏高"},
    "voltage_low": {"metric": "voltage_a", "limit": 352.0, "level": "warning", "msg": "A相电网电压偏低"},
    "temperature_high": {"metric": "temperature_c", "limit": 68.0, "level": "critical", "msg": "设备模块温度过高"},
    "power_factor_low": {"metric": "power_factor", "limit": 0.90, "level": "warning", "msg": "功率因数低于并网标准"},
}

# 硬件日志多厂商字段别名映射
FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "record_uid": ("record_uid", "uid", "frame_id"),
    "device_id": ("device_id", "dev_id", "devId", "sn"),
    "ts": ("ts", "timestamp", "time", "report_time"),
    "power_kw": ("power_kw", "pwr", "active_power"),
    "energy_kwh": ("energy_kwh", "kwh", "energy"),
    "voltage_a": ("voltage_a", "Va", "V_a", "u_a"),
    "voltage_b": ("voltage_b", "Vb", "V_b", "u_b"),
    "voltage_c": ("voltage_c", "Vc", "V_c", "u_c"),
    "current_a": ("current_a", "Ia", "I_a", "i_a"),
    "current_b": ("current_b", "Ib", "I_b", "i_b"),
    "current_c": ("current_c", "Ic", "I_c", "i_c"),
    "power_factor": ("power_factor", "pf"),
    "frequency_hz": ("frequency_hz", "freq"),
    "temperature_c": ("temperature_c", "temp", "module_temp"),
    "irradiance_wm2": ("irradiance_wm2", "irradiance", "ghi"),
    "wind_speed_ms": ("wind_speed_ms", "wind_speed", "wind"),
}


@dataclass(frozen=True)
class CleanTelemetryRecord:
    """Normalized and validated telemetry record ready for database storage."""

    record_uid: str
    device_id: str
    ts: str
    power_kw: float
    energy_kwh: float
    voltage_a: float
    voltage_b: float
    voltage_c: float
    current_a: float
    current_b: float
    current_c: float
    power_factor: float
    frequency_hz: float
    temperature_c: float
    irradiance_wm2: float | None = None
    wind_speed_ms: float | None = None


@dataclass
class PipelineRunSummary:
    """Statistics produced by one data cleaning run."""

    started_at: str
    source_name: str
    total_records: int = 0
    valid_records: int = 0
    dropped_missing_field: int = 0
    dropped_out_of_range: int = 0
    dropped_duplicate: int = 0
    dropped_invalid_format: int = 0
    alarms_generated: int = 0

    @property
    def pass_rate(self) -> float:
        if self.total_records == 0:
            return 100.0
        return round((self.valid_records / self.total_records) * 100.0, 2)
