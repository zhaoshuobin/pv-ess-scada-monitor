"""Industrial SCADA data schema, station/device registry, and physical thresholds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# 双站场台账（山东新能源真实运维场景）
STATIONS: list[dict[str, Any]] = [
    {
        "station_id": "SD-JN-01",
        "name": "济宁一期 5.2MW 光储示范站",
        "location": "山东·济宁高新区",
        "capacity_mw": 5.2,
        "gateway_protocol": "Modbus-TCP / MQTT",
        "gateway_host": "192.168.10.250:1883",
        "gateway_latency_ms": 18,
    },
    {
        "station_id": "SD-LY-02",
        "name": "临沂二期 3.6MW 屋顶光伏站",
        "location": "山东·临沂经开区",
        "capacity_mw": 3.6,
        "gateway_protocol": "IEC-104 / Modbus-TCP",
        "gateway_host": "192.168.20.250:2404",
        "gateway_latency_ms": 24,
    },
]

# 16 台标准化工业设备台账（含真实厂商型号、SN 序列号、采集协议与网关地址）
STATION_DEVICES: list[dict[str, Any]] = [
    # --- 济宁一期 (SD-JN-01): 10 台 ---
    {"device_id": "INV-JN-01", "station_id": "SD-JN-01", "name": "A区1号组串逆变器", "device_type": "inverter", "zone": "A区光伏方阵", "manufacturer": "阳光电源", "model": "SG110CX", "serial_no": "SG202503A001", "protocol": "Modbus-TCP", "gateway_ip": "192.168.10.21:502", "comm_latency_ms": 14, "rated_power_kw": 550.0},
    {"device_id": "INV-JN-02", "station_id": "SD-JN-01", "name": "A区2号组串逆变器", "device_type": "inverter", "zone": "A区光伏方阵", "manufacturer": "阳光电源", "model": "SG110CX", "serial_no": "SG202503A002", "protocol": "Modbus-TCP", "gateway_ip": "192.168.10.22:502", "comm_latency_ms": 16, "rated_power_kw": 550.0},
    {"device_id": "INV-JN-03", "station_id": "SD-JN-01", "name": "A区3号组串逆变器", "device_type": "inverter", "zone": "A区光伏方阵", "manufacturer": "华为数字能源", "model": "SUN2000-100KTL-M2", "serial_no": "HW202504A018", "protocol": "Modbus-TCP", "gateway_ip": "192.168.10.23:502", "comm_latency_ms": 21, "rated_power_kw": 500.0},
    {"device_id": "INV-JN-04", "station_id": "SD-JN-01", "name": "B区1号组串逆变器", "device_type": "inverter", "zone": "B区光伏方阵", "manufacturer": "华为数字能源", "model": "SUN2000-100KTL-M2", "serial_no": "HW202504B009", "protocol": "Modbus-TCP", "gateway_ip": "192.168.10.24:502", "comm_latency_ms": 17, "rated_power_kw": 500.0},
    {"device_id": "INV-JN-05", "station_id": "SD-JN-01", "name": "B区2号组串逆变器", "device_type": "inverter", "zone": "B区光伏方阵", "manufacturer": "阳光电源", "model": "SG110CX", "serial_no": "SG202503B011", "protocol": "Modbus-TCP", "gateway_ip": "192.168.10.25:502", "comm_latency_ms": 19, "rated_power_kw": 550.0},
    {"device_id": "CMB-JN-01", "station_id": "SD-JN-01", "name": "A区智能直流汇流箱", "device_type": "combiner", "zone": "A区光伏方阵", "manufacturer": "正泰新能源", "model": "PVX-16/1500", "serial_no": "CH202502C001", "protocol": "MQTT-JSON", "gateway_ip": "192.168.10.41:1883", "comm_latency_ms": 22, "rated_power_kw": 350.0},
    {"device_id": "CMB-JN-02", "station_id": "SD-JN-01", "name": "B区智能直流汇流箱", "device_type": "combiner", "zone": "B区光伏方阵", "manufacturer": "正泰新能源", "model": "PVX-16/1500", "serial_no": "CH202502C002", "protocol": "MQTT-JSON", "gateway_ip": "192.168.10.42:1883", "comm_latency_ms": 0, "rated_power_kw": 350.0},
    {"device_id": "ESS-JN-01", "station_id": "SD-JN-01", "name": "1号磷酸铁锂储能舱", "device_type": "storage", "zone": "储能升压区", "manufacturer": "宁德时代", "model": "EnerC-500kW/1MWh", "serial_no": "CATL2501E01", "protocol": "IEC-104", "gateway_ip": "192.168.10.61:2404", "comm_latency_ms": 12, "rated_power_kw": 500.0},
    {"device_id": "ESS-JN-02", "station_id": "SD-JN-01", "name": "2号磷酸铁锂储能舱", "device_type": "storage", "zone": "储能升压区", "manufacturer": "宁德时代", "model": "EnerC-500kW/1MWh", "serial_no": "CATL2501E02", "protocol": "IEC-104", "gateway_ip": "192.168.10.62:2404", "comm_latency_ms": 13, "rated_power_kw": 500.0},
    {"device_id": "MET-JN-01", "station_id": "SD-JN-01", "name": "济宁站综合环境气象站", "device_type": "weather", "zone": "气象监测区", "manufacturer": "华云升达", "model": "HY-WDC6E", "serial_no": "HY202501M01", "protocol": "MQTT-JSON", "gateway_ip": "192.168.10.81:1883", "comm_latency_ms": 26, "rated_power_kw": 0.0},
    # --- 临沂二期 (SD-LY-02): 6 台 ---
    {"device_id": "INV-LY-01", "station_id": "SD-LY-02", "name": "1号厂房屋顶逆变器", "device_type": "inverter", "zone": "1号厂房屋顶", "manufacturer": "锦浪科技", "model": "GCI-110K-5G", "serial_no": "GL202505R001", "protocol": "Modbus-TCP", "gateway_ip": "192.168.20.21:502", "comm_latency_ms": 20, "rated_power_kw": 500.0},
    {"device_id": "INV-LY-02", "station_id": "SD-LY-02", "name": "2号厂房屋顶逆变器", "device_type": "inverter", "zone": "2号厂房屋顶", "manufacturer": "锦浪科技", "model": "GCI-110K-5G", "serial_no": "GL202505R002", "protocol": "Modbus-TCP", "gateway_ip": "192.168.20.22:502", "comm_latency_ms": 23, "rated_power_kw": 500.0},
    {"device_id": "INV-LY-03", "station_id": "SD-LY-02", "name": "3号厂房屋顶逆变器", "device_type": "inverter", "zone": "2号厂房屋顶", "manufacturer": "阳光电源", "model": "SG110CX", "serial_no": "SG202505R003", "protocol": "Modbus-TCP", "gateway_ip": "192.168.20.23:502", "comm_latency_ms": 25, "rated_power_kw": 500.0},
    {"device_id": "CMB-LY-01", "station_id": "SD-LY-02", "name": "屋顶并网汇流箱", "device_type": "combiner", "zone": "1号厂房屋顶", "manufacturer": "正泰新能源", "model": "PVX-12/1500", "serial_no": "CH202505C011", "protocol": "MQTT-JSON", "gateway_ip": "192.168.20.41:1883", "comm_latency_ms": 28, "rated_power_kw": 300.0},
    {"device_id": "ESS-LY-01", "station_id": "SD-LY-02", "name": "临沂工商业储能柜", "device_type": "storage", "zone": "储能配电室", "manufacturer": "比亚迪储能", "model": "MC-Cube-T", "serial_no": "BYD2505E01", "protocol": "IEC-104", "gateway_ip": "192.168.20.61:2404", "comm_latency_ms": 19, "rated_power_kw": 400.0},
    {"device_id": "MET-LY-01", "station_id": "SD-LY-02", "name": "临沂站屋顶气象站", "device_type": "weather", "zone": "气象监测区", "manufacturer": "华云升达", "model": "HY-WDC6E", "serial_no": "HY202505M02", "protocol": "MQTT-JSON", "gateway_ip": "192.168.20.81:1883", "comm_latency_ms": 29, "rated_power_kw": 0.0},
]

DEVICE_MAP: dict[str, dict[str, Any]] = {d["device_id"]: d for d in STATION_DEVICES}
DEVICE_ID_SET = set(DEVICE_MAP.keys())
STATION_ID_SET = {s["station_id"] for s in STATIONS}

# 物理合理区间（超出即判定为传感器异常脏数据并拦截）
METRIC_BOUNDS: dict[str, tuple[float, float]] = {
    "power_kw": (0.0, 680.0),
    "energy_kwh": (0.0, 1200.0),
    "voltage_a": (0.0, 480.0),
    "voltage_b": (0.0, 480.0),
    "voltage_c": (0.0, 480.0),
    "current_a": (0.0, 1200.0),
    "current_b": (0.0, 1200.0),
    "current_c": (0.0, 1200.0),
    "power_factor": (0.5, 1.0),
    "frequency_hz": (48.0, 52.0),
    "temperature_c": (-30.0, 110.0),
    "dc_voltage_v": (0.0, 1100.0),
    "dc_current_a": (0.0, 1000.0),
    "conversion_eff_pct": (0.0, 99.8),
    "soc_pct": (0.0, 100.0),
    "irradiance_wm2": (0.0, 1500.0),
    "wind_speed_ms": (0.0, 45.0),
}

# 工业运维告警规则（含真实告警码）
ALARM_THRESHOLDS: dict[str, dict[str, Any]] = {
    "voltage_high": {"code": "E-GRID-008", "metric": "voltage_a", "limit": 412.0, "level": "warning", "msg": "A相并网电压偏高"},
    "voltage_low": {"code": "E-GRID-009", "metric": "voltage_a", "limit": 352.0, "level": "warning", "msg": "A相并网电压偏低"},
    "temperature_high": {"code": "E-INV-019", "metric": "temperature_c", "limit": 66.0, "level": "critical", "msg": "逆变器IGBT模块过温"},
    "power_factor_low": {"code": "E-GRID-015", "metric": "power_factor", "limit": 0.90, "level": "warning", "msg": "并网功率因数低于国标阈值"},
    "mppt_dispersion": {"code": "E-INV-042", "metric": "mppt_dispersion", "limit": 18.0, "level": "warning", "msg": "直流组串MPPT支路电流离散率超限"},
    "soc_low": {"code": "E-BMS-014", "metric": "soc_pct", "limit": 18.0, "level": "warning", "msg": "储能电池SOC低于保护下限"},
}

# 多厂商硬件日志字段别名映射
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
    "dc_voltage_v": ("dc_voltage_v", "v_dc", "dc_v"),
    "dc_current_a": ("dc_current_a", "i_dc", "dc_i"),
    "conversion_eff_pct": ("conversion_eff_pct", "eff", "efficiency"),
    "mppt_strings": ("mppt_strings", "mppt", "strings_i"),
    "soc_pct": ("soc_pct", "soc"),
    "charge_state": ("charge_state", "ess_mode"),
    "irradiance_wm2": ("irradiance_wm2", "irradiance", "ghi"),
    "wind_speed_ms": ("wind_speed_ms", "wind_speed", "wind"),
}


@dataclass(frozen=True)
class CleanTelemetryRecord:
    """Normalized and validated SCADA telemetry record ready for database storage."""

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
    dc_voltage_v: float = 0.0
    dc_current_a: float = 0.0
    conversion_eff_pct: float = 0.0
    mppt_strings: list[float] | None = None
    soc_pct: float | None = None
    charge_state: str | None = None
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
