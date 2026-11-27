# ASTA — A 股短线量化分析系统

> ⚠️ **免责声明 / DISCLAIMER**
>
> 本项目**纯属个人技术研究与学习用途（academic / research only）**，不构成任何投资建议、
> 不提供任何荐股服务、不承诺任何收益，也不对任何人依据本项目内容进行的交易行为负责。
>
> - 本项目输出的一切评分、排名、信号，均为**算法在历史数据上的计算结果**，
>   不代表未来走势，也不构成买卖要约或投资顾问服务。
> - 中国证券市场个人投资者不应将任何自动化评分系统作为交易决策的唯一依据。
> - 代码中所有策略权重、风控阈值**均已在开源版本中脱敏**，不是实盘使用参数。
> - 使用本项目即表示你已知悉并同意：**投资有风险，盈亏自负**。
> - 本项目不包含、也不会提供任何实时行情接口密钥、券商交易接口、自动下单功能。
>
> **This project is for research and educational purposes only. Nothing here is
> financial advice. All scoring weights are desensitized. Trade at your own risk.**

---

## 项目简介

ASTA 是一个面向 A 股沪市主板的**短线量化分析流水线**，完整实现了从数据采集
到因子计算、评分建模、回测验证的闭环。它**只做决策辅助**（输出评分与排名），
不接任何交易接口、不自动下单。

系统的核心设计取向：

1. **多因子截面百分位建模** —— 不使用绝对阈值打分，而是每个交易日把所有股票放进同一
   截面做 percentile 排名，再按维度加权汇总，天然规避不同市场环境下指标量纲漂移的问题。
2. **可回测、可寻优** —— 策略参数与回测框架解耦，参数寻优有独立脚本，方便做
   样本内外验证，而不是拍脑袋定阈值。
3. **工程化流水线** —— 数据采集、清洗、因子增量计算、每日评分、结果落盘全链路脚本化，
   可用 Windows 任务计划定时运行。

## 技术栈

| 层 | 技术 |
|---|---|
| 数据处理 | Python 3.11 / pandas / NumPy / scikit-learn |
| 数据存储 | MySQL + SQLAlchemy + PyMySQL |
| 数据源 | akshare / baostock / 新浪财经公开行情接口 |
| 后端服务 | FastAPI + uvicorn |
| 前端 | React 18 + Vite + React Router |
| 特征工程 | MA / MACD / RSI / KDJ / BOLL / ATR / 量比 / 突破 / 动量 等 |

## 目录结构

```
ASTA/
├── config/                      # 配置层
│   ├── db_config.py             # 数据库连接（从环境变量读取）
│   ├── factor_config.py         # 技术指标周期参数（通用默认值）
│   └── strategy_config.py       # 策略参数（已脱敏，仅保留结构）
│
├── backend/
│   ├── data/                    # 数据采集与清洗
│   │   ├── fetchers/            # akshare / sina 两套 fetcher
│   │   ├── data_updater.py      # 增量行情更新
│   │   └── cleaner.py           # 缺失值/异常值处理
│   │
│   ├── database/                # 连接池与建表迁移
│   │
│   ├── factor/                  # 因子层
│   │   ├── indicators/          # 单指标实现（ma/macd/rsi/kdj/boll/atr/volume）
│   │   ├── factor_engine.py     # 因子编排与增量计算
│   │   └── factor_calculator.py # 单日因子计算入口
│   │
│   ├── strategy/                # 策略层
│   │   ├── scoring/             # 五个维度的独立评分器
│   │   ├── score_aggregator.py   # 截面百分位 + 加权汇总
│   │   ├── ranker.py            # 排名与输出
│   │   ├── backtest.py          # 基础回测
│   │   ├── backtest_v2.py       # 三重风控 / 偏差修正版回测
│   │   └── backtest_optimize.py # 参数寻优框架
│   │
│   ├── model/
│   │   ├── ml_trainer.py        # 梯度提升树训练与推理
│   │   └── market_timing.py     # 市场状态判断
│   │
│   ├── analyst/                 # 分析结果自然语言化
│   ├── journal/                 # 交易日志
│   ├── app/                     # 桌面端 + AI 问答模块
│   └── server.py                # FastAPI 服务入口
│
├── scripts/                     # 流水线与运维脚本
│   ├── build_calendar.py        # 交易日历初始化
│   ├── full_factor_build.py     # 全量因子构建
│   ├── daily_pipeline.py        # 每日流水线（更新→因子→评分→输出）
│   ├── grid_search.py           # 网格搜索寻优
│   ├── data_quality_check.py    # 数据质量校验
│   └── *.bat / *.sh             # 定时任务与批量补数据
│
└── frontend/                    # React 可视化前端
```

## 核心流程

```
行情数据采集
     ↓
数据清洗（停牌/涨跌停/缺失值处理）
     ↓
技术指标计算（MA/MACD/RSI/KDJ/BOLL/ATR/量比/突破/动量）
     ↓
衍生因子构建（均线排列、距离、斜率、波动率、回撤）
     ↓
┌─────────────────────────────────────────┐
│  截面百分位评分（每个交易日独立截面）      │
│  ├─ 趋势维：均线结构 + 趋势强度 + RSI     │
│  ├─ 突破维：20/60 日突破 + 短期动量       │
│  ├─ 量能维：短/中期量比                   │
│  ├─ 强度维：RSI6 + MACD + BOLL 位置 + KDJ │
│  ├─ 风险维：超买/涨幅极端/波动/回撤（反向）│
│  ├─ 资金维：北向持仓变化                  │
│  └─ 模型维：梯度提升树预测概率            │
└─────────────────────────────────────────┘
     ↓
加权汇总 → 综合评分 → 排名 → TOP N
     ↓
回测验证（移动止损 + 成本建模 + 生存偏差修正）
```

## 设计要点

**1. 为什么用截面百分位而不是绝对阈值**

绝对阈值（如「RSI > 70 算超买」）在不同波动率环境下会失效：牛市里所有股票 RSI 都高，
熊市里都低。截面百分位把「今天这只股票在全市场排第几」作为分数，量纲自然统一，
也不需要为不同市场状态维护多套阈值。

**2. 风险维度要反向处理**

其他维度都是「越高越好」，风险维度是「越极端越差」。实现上把风险因子先取绝对值或
做 clip 变换（如 `max(0, rsi - 50)`），再统一用 `direction = -1` 翻转，保证加权时方向一致。

**3. 回测的偏差修正**

- **生存偏差**：用全历史股票池，而不是「当前还在上市的股票」，否则退市/ST 的样本被剔除，
  回测收益虚高。
- **前视偏差**：因子计算严格只用当日及之前的数据，评分日的 T+1 才作为入场价。
- **成本建模**：佣金 + 印花税（仅卖出）+ 滑点，逐笔扣除。

**4. 数据依赖与容错**

行情源（新浪 / akshare / baostock）都有偶发限流和缺失，因此提供了多个补数据脚本
（`backfill_*.py`、`fill_missing.py`、`refetch_close.py`）以及数据质量校验脚本，
可断点续跑。

## 快速开始

### 1. 环境准备

```bash
# 建议 Python 3.10+
pip install -r requirements.txt
```

### 2. 配置数据库

本项目不包含任何真实凭据。通过环境变量注入：

```bash
# Windows PowerShell
$env:ASTA_DB_HOST="localhost"
$env:ASTA_DB_PORT="3306"
$env:ASTA_DB_USER="your_user"
$env:ASTA_DB_PASSWORD="your_password"
$env:ASTA_DB_NAME="stock_data"

# Linux / macOS
export ASTA_DB_HOST=localhost
export ASTA_DB_USER=your_user
export ASTA_DB_PASSWORD=your_password
export ASTA_DB_NAME=stock_data
```

也可在项目根目录创建 `.env` 文件（已被 `.gitignore` 排除），或直接修改
`config/db_config.py` 的默认值。

### 3. 初始化并构建因子

```bash
python scripts/build_calendar.py       # 交易日历
python scripts/full_factor_build.py    # 全量因子（首次较慢）
```

### 4. 每日运行

```bash
python scripts/daily_pipeline.py
```

一条命令完成：增量数据更新 → 因子计算 → 评分排名 → 结果落盘。

### 5. 启动服务

```bash
# 后端 API
python backend/server.py

# 前端
cd frontend && npm install && npm run dev
```

## 关于策略参数的说明

开源版本中，**所有经过参数寻优得出的具体数值都已替换或移除**，包括：

- 各维度之间的加权系数
- 评分阈值、信号确认数量
- 硬止损位、移动止损梯度
- 持仓周期上限、单票仓位比例

保留的是**方法论与代码结构**：如何构建因子、如何做截面百分位、如何组织多维度评分、
如何做参数搜索与回测验证。如果你要复现或借鉴，请**用自己的数据重新做参数寻优**，

参考：
- `backend/strategy/backtest_v2.py` —— 回测框架与偏差修正写法
- `backend/strategy/backtest_optimize.py` —— 参数寻优调用方式
- `scripts/grid_search.py` —— 搜索空间定义与结果排序

参数寻优本身是一个**容易过拟合**的过程。建议至少做样本内/样本外切分，
或使用滚动窗口验证，避免只看单一区间的最优解。

## 许可证

本项目采用 MIT License。再次强调：**仅供学习研究，不构成投资建议。**
