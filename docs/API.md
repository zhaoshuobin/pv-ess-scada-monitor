# RESTful API 接口文档

- **Base URL**: `http://127.0.0.1:8000/api/v1`
- **在线交互文档 (Swagger UI)**: `http://127.0.0.1:8000/docs`
- **统一响应格式**：

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

---

## 接口清单（共 12 个）

### 1. 服务健康检查
- `GET /api/v1/health`
- 返回服务运行状态、服务器时间、最新遥测时间戳、入库遥测条数与注册设备数量。

### 2. 电站核心 KPI 汇总
- `GET /api/v1/overview/kpi`
- 返回今日发电量 (`today_energy_kwh`)、累计发电量 (`total_energy_mwh`)、当前实时功率 (`current_power_kw`)、装机利用率 (`utilization_pct`)、等效利用小时 (`equivalent_hours`)、设备在线率 (`online_rate_pct`)、活动告警数 (`active_alarms`)、平均功率因数、电网频率与 CO₂ 减排估算。

### 3. 发电量与实时功率趋势
- `GET /api/v1/power/trend?range=24h`
- Query 参数：`range` 可选 `24h`（默认，近 24 小时 30 分钟粒度）或 `7d`（近 7 天按日汇总）。

### 4. 三相电压与电流实时波动曲线
- `GET /api/v1/electrical/realtime?device_id=INV-A01&limit=24`
- Query 参数：
  - `device_id`（可选）：指定设备编号；为空时返回全站并网母线电压均值与总电流曲线。
  - `limit`（可选，默认 `24`，范围 `5~96`）：返回采样点数。

### 5. 设备台账与实时状态列表
- `GET /api/v1/devices?device_type=inverter&status=online`
- Query 参数：`device_type`（`inverter | combiner | storage | weather`）、`status`（`online | warning | fault | offline`）。

### 6. 设备运行状态分布统计
- `GET /api/v1/devices/status-summary`
- 返回按运行状态（`online / warning / fault / offline`）与设备类型分组的汇总计数。

### 7. 单台设备实时遥测与历史趋势
- `GET /api/v1/devices/{device_id}`
- 返回单台设备台账信息、最新一帧遥测、近 24 条历史趋势及最近 10 条告警记录。设备不存在时返回 `404`。

### 8. 气象站环境监测指标
- `GET /api/v1/environment/metrics`
- 返回光照辐照度 (`irradiance_wm2`)、环境温度 (`ambient_temp_c`)、光伏组件平均温度 (`module_temp_c`) 与风速 (`wind_speed_ms`)。

### 9. 告警事件列表
- `GET /api/v1/alarms?status=active&level=critical&limit=30`
- Query 参数：`status`（`active | acknowledged`）、`level`（`info | warning | critical`）、`limit`（默认 `30`）。

### 10. 确认/处理单条告警
- `POST /api/v1/alarms/{alarm_id}/ack`
- Request Body（可选）：
```json
{
  "operator": "运维值班员"
}
```
- 将指定告警置为 `acknowledged`，若该设备已无其他活动告警则自动恢复为 `online` 状态。

### 11. 数据采集与清洗质量统计
- `GET /api/v1/pipeline/stats`
- 返回历史采集批次总数、总上报条数、有效入库条数、清洗通过率 (`pass_rate_pct`)、各类脏数据拦截明细（缺字段、超量程、重复帧、格式非法）及最近 8 次清洗任务记录。

### 12. 触发传感器日志采集与清洗入库
- `POST /api/v1/pipeline/ingest`
- Request Body（可选）：
```json
{
  "source_name": "realtime_gateway",
  "dirty_ratio": 0.12
}
```
- 也支持在 `records` 字段直接传入自定义原始传感器 JSON 数组，执行清洗校验并实时写入数据库。
