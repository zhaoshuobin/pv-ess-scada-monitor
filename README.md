# 新能源电站设备实时监控大屏（运维可视化系统）

一套端到端的 **物联网（IoT）数据采集清洗 → RESTful API 服务 → 双端实时监控大屏** 运维可视化平台，面向光伏逆变器、智能汇流箱、磷酸铁锂储能单元及综合气象站等新能源电站核心设备，支撑运维团队日常监控与告警处置。

![监控大屏运行效果](docs/images/dashboard-preview.png)

---

## 核心特性

1. **Python 物联网数据采集与清洗链路 (`pipeline/`)**
   - 模拟光伏逆变器、汇流箱、储能变流器、气象站共 12 台终端持续上报传感器日志，并支持多厂商字段别名与带工程单位（如 `384.2V`、`410.5 kW`）的格式自动规范化。
   - 内置物理量程异常值过滤（拦截负发电量、电压尖峰、异常电网频率等脏数据）、必填字段校验、时间戳统一归一化（ISO-8601 +08:00）以及批次内/跨批次 `record_uid` 去重。
   - 自动记录每次清洗任务的通过率与各类型脏数据拦截统计，并依据阈值规则触发设备运维告警。

2. **12 个标准 RESTful API (`backend/`)**
   - 基于 Python FastAPI + SQLite 实现，统一响应封装格式，提供交互式 Swagger/OpenAPI 文档（`/docs`）及完整接口文档 [docs/API.md](docs/API.md)。
   - 覆盖电站核心 KPI、24h/7d 发电量与功率趋势、全站/单设备三相电压电流实时曲线、设备台账筛选、状态分布、气象环境、告警确认处理及实时采集触发。

3. **HTML5 / CSS3 / 原生 JS + ECharts 5 双端监控大屏 (`frontend/`)**
   - 实现 **12+ 项核心指标**实时可视化：今日/累计发电量、实时功率、装机利用率、等效利用小时、CO₂ 减排估算、三相电压/电流实时波动曲线、设备在线率与状态分布、光照辐照度仪表盘、组件/环境温度、风速及数据清洗质量监控。
   - **大屏 / PC 双端自适应**：支持大屏三列全屏监控视图与 PC 运维模式一键切换，内置 15 秒自动轮询刷新、设备点击联动曲线、告警一键确认及手动模拟采集上报。

---

## 系统架构

```mermaid
flowchart LR
    A["IoT 硬件传感器日志<br/>(逆变器 / 汇流箱 / 储能 / 气象站)"] --> B["Python 数据采集与清洗模块<br/>(格式规范化 / 异常值过滤 / 去重)"]
    B --> C[("SQLite 时序与业务库")]
    C --> D["FastAPI RESTful 服务<br/>(12 个标准接口 + OpenAPI)"]
    D --> E["HTML5 / CSS3 / JS + ECharts 大屏"]
    E --> F["大屏监控模式 / PC 运维模式双端适配"]
```

---

## 目录结构

```text
new-energy-station-monitor/
├── pipeline/                  # IoT 数据采集与清洗模块
│   ├── schema.py              # 设备台账、物理阈值、字段别名规范
│   ├── simulator.py           # 传感器日志模拟器（含可控脏数据注入）
│   └── cleaner.py             # 核心清洗器、去重入库、告警评估与历史初始化
├── backend/                   # RESTful API 后端服务
│   ├── database.py            # SQLite 建表与连接管理
│   ├── routes.py              # 12 个 /api/v1/* RESTful 接口实现
│   └── app.py                 # FastAPI 入口与静态资源托管
├── frontend/                  # 双端监控大屏前端
│   ├── index.html             # 主页面结构
│   ├── css/style.css          # 深色大屏主题与双端响应式布局
│   └── js/
│       ├── api.js             # 接口请求封装
│       ├── charts.js          # ECharts 5 图表渲染与自适应 resize
│       └── main.js            # 交互逻辑、轮询调度与双端模式切换
├── tests/                     # 自动化测试套件
│   ├── test_cleaner.py        # 数据清洗规则单元测试
│   └── test_api.py            # 12 个 RESTful API 集成测试
├── docs/
│   ├── API.md                 # RESTful API 完整接口文档
│   └── images/                # 运行截图
└── requirements.txt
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

# 3. 启动服务（首次启动将自动初始化近 7 天 + 近 24 小时模拟电站数据）
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

启动后访问：
- **监控大屏页面**：`http://127.0.0.1:8000`
- **Swagger 接口文档**：`http://127.0.0.1:8000/docs`

---

## 运行自动化验收测试

```bash
pytest -v
```

测试覆盖：
- `tests/test_cleaner.py`：多厂商别名与单位规范化、缺字段拦截、物理超量程过滤、非法格式校验、批次内与跨批次去重、阈值告警生成。
- `tests/test_api.py`：全部 12 个 RESTful API 的状态码、数据结构、筛选条件、告警确认与实时采集入库流程。
