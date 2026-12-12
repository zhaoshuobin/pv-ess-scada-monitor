# 新能源电站 SCADA 实时监控与运维可视化平台

一套面向分布式光伏与储能电站的端到端 **工业物联网（IoT）数据采集清洗 → RESTful API 服务 → SCADA 双端实时监控大屏** 系统，覆盖多站场集控、硬件协议报文抽检、直流 MPPT 支路诊断、告警消缺工单与运维 CSV 日报导出。

![SCADA 监控大屏运行效果](docs/images/dashboard-preview.png)

---

## 核心特性

1. **真实光伏/储能物理模型与双站场集控**
   - 内置 **济宁一期 5.2MW 光储示范站** 与 **临沂二期 3.6MW 屋顶光伏站** 共 16 台标准化工业终端（阳光电源 `SG110CX`、华为 `SUN2000-100KTL-M2`、锦浪 `GCI-110K-5G`、宁德时代 `EnerC-500kW/1MWh`、正泰汇流箱、华云气象站），包含厂商型号、SN 序列号、采集协议（`Modbus-TCP` / `MQTT-JSON` / `IEC-104`）与网关地址。
   - 遵循山东季节光照与分时电价规律：冬季日照 07:10–17:00（夜间辐照度归零、逆变器待机），储能按谷电充电 / 午间消纳 / 晚高峰削峰放电曲线运行；展示 **电站 PR（系统效率）、逆变转换效率、等效利用小时、储能 SOC 与充放电状态** 等核心工业 KPI。

2. **Python 物联网数据采集清洗与原始报文抽检 (`pipeline/`)**
   - 自动归一化多厂商字段别名与带工程单位的原始数值（如 `384.2V`、`728.5V`、`410.5 kW`、`98.5%`）。
   - 执行物理量程异常值过滤（拦截负发电量、电压尖峰、超频等脏数据）、必填字段校验、时间戳统一归一化（ISO-8601 +08:00）与 `record_uid` 批次内外去重。
   - 保留原始硬件帧与清洗标准化结果的审计抽检记录，可在前端 **「网关在线 · 报文抽检」** 抽屉中直观查看拦截原因（缺字段 / 超量程 / 重复帧 / 格式非法）。

3. **15 个标准 RESTful API 与运维报表导出 (`backend/`)**
   - 基于 Python FastAPI + SQLite 实现，自动提供交互式 Swagger/OpenAPI 文档（`/docs`），完整接口清单见 [docs/API.md](docs/API.md)。
   - 支持按站场筛选、单设备 4 路 MPPT 支路离散率诊断、带工业告警码（`E-INV-042` / `E-COMM-003` / `E-GRID-008`）与运维备注的消缺工单流，以及一键导出 UTF-8 CSV 交接班运维日报。

4. **紧凑工业 SCADA 双端可视化界面 (`frontend/`)**
   - 纯 **HTML5 / CSS3 / 原生 JavaScript + ECharts 5** 实现，零构建依赖；大屏模式精准适配 `1600×900` / `1920×1080` 视口，同时支持一键切换 **PC 运维模式** 与全屏展示。
   - 点击任意设备台账行可滑出 **设备技术档案与 4 路 MPPT 支路电流诊断抽屉**，直观定位遮挡/积灰导致的支路电流偏低问题，并支持联动主大屏三相电压/电流曲线。

---

## 系统架构

```mermaid
flowchart LR
    A["现场采集网关<br/>(Modbus-TCP / MQTT / IEC-104)"] --> B["Python 数据采集与清洗模块<br/>(字段与单位规范化 / 异常拦截 / 去重 / 抽检审计)"]
    B --> C[("SQLite 站场台账与时序库")]
    C --> D["FastAPI RESTful 服务<br/>(15 个标准接口 + CSV 导出 + OpenAPI)"]
    D --> E["HTML5 / CSS3 / JS + ECharts 5"]
    E --> F["SCADA 大屏集控模式 / PC 运维模式双端适配"]
```

---

## 快速启动

```bash
# 1. 创建并激活虚拟环境
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动服务（首次启动自动初始化双站场近 7 天 + 近 24 小时数据）
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

访问地址：
- **SCADA 监控大屏**：`http://127.0.0.1:8000`
- **Swagger 接口文档**：`http://127.0.0.1:8000/docs`

---

## 运行自动化验收测试

```bash
pytest -v
```

测试覆盖：
- `tests/test_cleaner.py`：多厂商字段与单位规范化、异常值与缺字段过滤、夜间零辐照度物理校验、MPPT 支路离散告警生成、原始报文抽检审计与批量 JSONL 入库。
- `tests/test_api.py`：全部 15 个 RESTful API 的状态码、站场筛选、MPPT 设备详情、原始报文抽检、带消缺备注的告警工单确认以及 CSV 报表导出。
