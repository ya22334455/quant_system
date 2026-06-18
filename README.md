# Python 量化交易系统

一个完整的端到端量化交易系统，覆盖数据采集、因子计算、策略信号、回测、风控到模拟盘执行的全流程。

```
数据采集 → 因子计算 → 策略信号 → 回测验证 → 风险控制 → 模拟/实盘执行 → Web监控
```

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
pip install streamlit plotly   # Web监控面板需要
```

### 2. 统一入口 main.py

所有功能通过 `main.py` 调度，在 PyCharm 中直接运行或命令行调用：

```bash
python main.py <command>
```

| 命令 | 说明 |
|------|------|
| `init` | 初始化数据库并下载历史数据（首次运行） |
| `update` | 增量更新最新数据（每日收盘后） |
| `validate` | 验证数据质量 |
| `factors` | 计算技术因子 |
| `signals` | 生成交易信号 |
| `candidates` | 生成候选清单 |
| `backtest` | 运行基础回测 |
| `backtest-risk` | 运行带风控的回测 |
| `execute` | 执行日度交易（模拟盘） |
| `dashboard` | 启动 Streamlit Web 面板（旧版，:8501） |
| `api` | 启动 FastAPI 后端（Vue 前端数据接口，:8000） |
| `web` | 启动 Vue 前端开发服务器（:5173） |
| `all` | 完整流程：update → factors → signals → execute |

查看帮助：

```bash
python main.py --help
```

### 3. 典型工作流

```bash
# 首次：初始化系统
python main.py init

# 每日收盘后：一键执行完整流程
python main.py all

# 随时：启动监控面板查看状态
python main.py dashboard      # 旧版 Streamlit 面板，访问 http://localhost:8501
```

### 4. 前后端分离面板（Vue + FastAPI，推荐）

新版监控面板采用前后端分离架构：FastAPI 提供 REST 接口，Vue3 + Element Plus + ECharts 做界面。

```bash
# 安装依赖（首次）
pip install --user -r requirements-api.txt   # 后端: fastapi + uvicorn
cd frontend && npm install && cd ..          # 前端: element-plus/echarts/axios/vue-router

# 启动（需要两个终端）
python main.py api      # 终端1: 后端  http://localhost:8000  (接口文档 /docs)
python main.py web      # 终端2: 前端  http://localhost:5173
```

浏览器打开 http://localhost:5173 即可。前端通过 Vite 代理把 `/api` 转发到后端 :8000。

| 接口 | 说明 |
|------|------|
| `GET /api/account/summary` | 最新账户摘要 |
| `GET /api/account/snapshot` | 净值快照序列（画曲线） |
| `GET /api/positions` | 当前持仓（含现价/盈亏） |
| `GET /api/trades` | 成交流水 |
| `GET /api/signals` | 策略信号 |
| `GET /api/risk/events` | 风控事件 |
| `GET /api/market/indices` | 指数行情 |

> 新旧面板并存：`dashboard`（Streamlit）仍可用，`api`+`web`（Vue）为新版。


---

## 项目结构

```
quant_system/
├── main.py                      # 统一入口（PyCharm运行此文件）
├── config/
│   └── config.yaml              # 配置：ETF池、指数、交易参数
├── data/
│   └── quant_system.db          # SQLite数据库
├── logs/                        # 所有输出（报告、CSV、日志）
├── src/
│   ├── data/                    # 数据层
│   │   ├── database.py          # 数据库操作
│   │   ├── fetch_data.py        # akshare数据获取
│   │   └── data_manager.py      # 数据管理
│   ├── factors/
│   │   └── technical.py         # 技术因子计算
│   ├── strategies/              # 策略层
│   │   ├── base.py              # 策略基类
│   │   ├── etf_rotation.py      # ETF轮动策略（主力）
│   │   └── trend_breakout.py    # 趋势突破策略
│   ├── backtest/                # 回测层
│   │   ├── engine.py            # 基础回测引擎
│   │   ├── engine_with_risk.py  # 带风控的回测引擎
│   │   ├── broker.py            # 虚拟券商
│   │   └── performance.py       # 性能指标
│   ├── risk/
│   │   └── risk_manager.py      # 风险管理（6大机制）
│   ├── execution/               # 执行层
│   │   ├── trading_plan.py      # 交易计划生成
│   │   ├── paper_trading.py     # 模拟盘模拟器
│   │   ├── position_tracker.py  # 持仓追踪
│   │   ├── broker_api.py        # 券商API接口
│   │   └── dashboard.py         # Web监控面板
│   ├── signal_generator.py      # 信号编排
│   └── *.py                     # 各功能入口（由main.py调用）
└── requirements.txt
```

---

## 系统功能

### 数据层
- 数据源：akshare（主），网络异常时自动生成模拟数据降级运行
- 覆盖：11个主要ETF + 3个市场指数
- 历史数据：2022-01 至今
- 存储：SQLite，8张数据表

### 因子层
20+ 技术指标：
- **趋势**：MA5/10/20/60、MACD、RSI
- **动量**：20d/10d/5d 收益率、排名
- **量能**：成交量MA、量比、换手率
- **波动**：20日波动率、振幅、价格位置

### 策略层
- **ETF轮动**（主力）：按20日收益排名取前2 + MA20过滤 + 市场环境判断
- **趋势突破**：MA交叉检测（框架就绪）
- 可扩展：继承 `BaseStrategy` 添加新策略

### 回测层
- 逐日模拟，含佣金、印花税、滑点
- 性能指标：总收益、年化、最大回撤、Sharpe比率、胜率、盈亏比
- 输出详细报告和交易记录

### 风控层（6大机制）
1. 单笔止损（亏损8%自动卖出）
2. 单笔止盈（盈利20%自动卖出）
3. 单票仓位限制（最大20%）
4. 总仓位限制（最大90%）
5. 最大回撤控制（15%预警，22.5%熔断）
6. 市场环境过滤（价格 vs MA20）

### 执行层
- **交易计划生成**：根据信号生成买卖订单，含止损/止盈价
- **模拟盘**：虚拟账户执行，真实计算佣金
- **持仓追踪**：实时持仓、理论 vs 实际盈亏对比
- **券商接口**：抽象层支持 QMT、Ptrade、聚宽（可扩展掘金、米筐）

### 监控层
Web面板（Streamlit），5个标签页：
- 账户概览（净值曲线、盈亏、收益率）
- 持仓管理（明细 + 分布）
- 交易记录（可筛选 + 统计）
- 风控监控（事件追踪）
- 今日信号（信号列表 + 评分）

---

## 数据库结构

| 表名 | 用途 |
|------|------|
| `etf_daily` | ETF日线行情 |
| `index_daily` | 指数日线行情 |
| `trade_calendar` | 交易日历 |
| `factor_daily` | 技术因子 |
| `signal_daily` | 策略信号 |
| `trade_log` | 成交记录 |
| `paper_trading_log` | 模拟盘交易记录 |
| `paper_trading_snapshot` | 模拟盘日度快照 |
| `execution_log` | 执行对比（计划 vs 实际） |

行情字段：`trade_date, code, open, high, low, close, volume, amount, pct_chg`

---

## 配置说明

编辑 `config/config.yaml`：

```yaml
database:
  path: "data/quant_system.db"

trading:
  commission: 0.0002    # 佣金 万分之2
  tax: 0.0005           # 印花税 万分之5
  slippage: 0.001       # 滑点 万分之10
  start_capital: 100000 # 初始资金

etf_pool:               # ETF池（11个）
  - code: "510300"
    name: "沪深300ETF"
  # ...

market_indices:         # 市场环境指数
  - code: "000300"
    name: "沪深300"
  # ...
```

风控参数在 `src/risk/risk_manager.py` 的 `RiskLimit` 中调整（止损8%、止盈20%、单票20%、总仓90%、回撤15%等）。

---

## Web 监控面板

```bash
python main.py dashboard
```

访问 **http://localhost:8501**

- 本地访问：http://localhost:8501
- 同网络设备：http://[本机IP]:8501（如 http://192.168.1.100:8501）
- 自定义端口：`streamlit run src/execution/dashboard.py --server.port 8502`

如面板无数据，先运行 `python main.py execute` 生成数据。

---

## 输出文件

所有输出在 `logs/` 目录：

```
logs/
├── signals_*.txt                  # 信号报告
├── candidates_*.txt               # 候选清单
├── backtest_*.txt                 # 回测报告
├── backtest_risk_*.txt            # 风控回测报告
├── daily_values_*.csv             # 日度净值
├── risk_events_*.csv              # 风控事件
├── trades_*.csv                   # 交易记录
├── trading_plans/                 # 每日交易计划
│   └── trading_plan_*.csv
└── trading_execution_*.txt        # 执行报告
```

---

## 故障排查

| 问题 | 解决 |
|------|------|
| `ModuleNotFoundError: akshare` | `pip install -r requirements.txt` |
| `ModuleNotFoundError: streamlit` | `pip install streamlit plotly` |
| 网络超时 / 数据为空 | akshare有速率限制，稍后重试 `python main.py update` |
| 面板无数据 | 先运行 `python main.py execute` |
| Windows终端中文乱码 | main.py已自动处理；其他脚本设 `PYTHONIOENCODING=utf-8` |
| 端口8501被占用 | `streamlit run src/execution/dashboard.py --server.port 8502` |

---

## 注意事项

1. `init` 只需运行一次，日常用 `update`
2. 首次下载历史数据较慢（akshare速率限制），可让脚本后台运行
3. 模拟盘使用虚拟资金，实盘需配置券商API（见 `src/execution/broker_api.py`）
4. 实盘部署前建议模拟盘运行至少30天，验证理论与实际盈亏差异

---

> 设计文档见 `Python量化交易系统搭建计划书.md`
