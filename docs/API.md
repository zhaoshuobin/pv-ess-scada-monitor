# RESTful API 接口文档（SCADA 生产增强版）

- **Base URL**: `http://127.0.0.1:8000/api/v1`
- **在线交互文档 (Swagger UI)**: `http://127.0.0.1:8000/docs`
- **统一 JSON 响应格式**：

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

---

## 接口清单（共 15 个）

| # | Method & Path | 说明 |
|---|---|---|
| 1 | `GET /api/v1/health` | 服务健康检查、最新遥测时间、站场/设备总数 |
| 2 | `GET /api/v1/stations` | 站场列表与 Modbus-TCP / MQTT / IEC-104 网关延迟概览 |
| 3 | `GET /api/v1/overview/kpi?station_id=` | 电站核心 KPI（含 PR 系统效率、逆变器转换效率、储能 SOC、等效利用小时） |
| 4 | `GET /api/v1/power/trend?range=24h\|7d&station_id=` | 发电量与实时功率趋势 |
| 5 | `GET /api/v1/electrical/realtime?device_id=&station_id=&limit=24` | 三相电压与电流实时波动曲线 |
| 6 | `GET /api/v1/devices?station_id=&device_type=&status=` | 设备台账（含厂商型号、SN、协议、IP 与最新遥测） |
| 7 | `GET /api/v1/devices/status-summary?station_id=` | 设备运行状态与类型分布统计 |
| 8 | `GET /api/v1/devices/{device_id}` | 单台设备档案、4 路 MPPT 支路诊断、历史趋势与告警 |
| 9 | `GET /api/v1/environment/metrics?station_id=` | 气象站环境监测指标（辐照度、组件/环境温度、风速） |
| 10 | `GET /api/v1/alarms?station_id=&status=&level=&limit=30` | 告警工单列表（含工业告警码 `E-INV-*` / `E-GRID-*` / `E-COMM-*`） |
| 11 | `POST /api/v1/alarms/{alarm_id}/ack` | 消缺确认并记录运维人员与 `resolution_note` 消缺备注 |
| 12 | `GET /api/v1/pipeline/stats` | 数据采集与清洗质量统计（通过率与 4 类脏数据拦截明细） |
| 13 | `GET /api/v1/pipeline/samples?status=accepted\|dropped&limit=16` | 原始硬件报文与清洗后标准数据实时抽检对照 |
| 14 | `POST /api/v1/pipeline/ingest` | 网关报文回放或自定义 JSON 批量清洗入库 |
| 15 | `GET /api/v1/reports/export?station_id=` | 导出 UTF-8 CSV 运维交接班报表 |
