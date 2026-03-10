# 命令详解：python3 -m jobs.snapshot_all --as-of 2026-03-09 --backfill-days 1

## 📌 命令作用

这个命令会**自动从4个交易所获取完整的加密货币市场数据**，并保存到本地文件和数据库。

---

## 🔧 参数说明

### `--as-of 2026-03-09`
- **含义**: 数据快照日期
- **作用**: 指定要获取哪一天的数据
- **格式**: YYYY-MM-DD

### `--backfill-days 1`
- **含义**: 回填天数
- **作用**: 从 `as-of` 日期往前推多少天开始获取数据
- **时间范围**: `[as-of - backfill_days, as-of]`

**示例**:
```bash
--as-of 2026-03-09 --backfill-days 1
# 时间范围: 2026-03-08 00:00:00 ~ 2026-03-09 23:59:59

--as-of 2026-03-09 --backfill-days 30  
# 时间范围: 2026-02-07 00:00:00 ~ 2026-03-09 23:59:59
```

---

## 📊 执行流程（三阶段）

### 🎯 入口文件：`jobs/snapshot_all.py`

```python
def main():
    # 1. 解析命令行参数
    parser = argparse.ArgumentParser()
    add_common_args(parser)  # 添加 --as-of 和 --backfill-days
    args = parser.parse_args()
    
    # 2. 构建运行上下文（初始化所有客户端、数据库连接等）
    ctx = build_context(as_of=args.as_of, backfill_days=args.backfill_days)
    
    # 3. 执行完整快照（三个阶段）
    summary = run_snapshot_all(ctx)
    
    # 4. 打印结果
    pprint(summary)
```

---

## 🔄 三阶段数据采集

### 阶段 1️⃣ : `run_snapshot_exchange_info(ctx)`
**获取交易对元数据**

```
调用流程：
├─ extract/binance.py::fetch_exchange_info()
│  └─ clients/binance.py::exchange_info() → Binance API
├─ extract/okx.py::fetch_instruments()
│  └─ clients/okx.py::instruments() → OKX API
├─ extract/coinbase.py::fetch_products()
│  └─ clients/coinbase.py::products() → Coinbase API
└─ extract/gate.py::fetch_products()
   └─ clients/gate.py::products() → Gate.io API

保存位置：
├─ data/raw/<exchange>/exchange_info/dt=2026-03-09/run=<uuid>/*.json
└─ PostgreSQL: stg_instruments 表
```

**获取的数据**:
- 交易对列表（BTCUSDT, ETHUSDT等）
- 交易对状态（TRADING, HALT等）
- 基础币/报价币信息
- 市场类型（spot/usdm/coinm）

---

### 阶段 2️⃣ : `run_snapshot_klines(ctx)`
**获取K线数据（OHLCV）**

```
调用流程：
├─ extract/binance.py::fetch_klines_and_index_price()
│  ├─ clients/binance.py::klines() → 现货/期货K线
│  └─ clients/binance.py::index_price_klines() → 指数价格K线
├─ extract/okx.py::fetch_index_candles()
│  ├─ clients/okx.py::history_candles() → 市场K线
│  └─ clients/okx.py::history_index_candles() → 指数K线
├─ extract/coinbase.py::fetch_spot_data()
│  └─ clients/coinbase.py::candles() → 现货K线
└─ extract/gate.py::fetch_spot_data()
   └─ clients/gate.py::candles() → 现货K线

保存位置：
├─ data/raw/<exchange>/klines/dt=2026-03-09/run=<uuid>/*.json
└─ PostgreSQL: stg_ohlcv 表
```

**获取的数据**:
- 开盘价、最高价、最低价、收盘价（OHLC）
- 成交量（Volume）
- 时间周期：1m（1分钟）、1h（1小时）

---

### 阶段 3️⃣ : `run_snapshot_perp_metrics(ctx)`
**获取永续合约指标**

```
调用流程：
├─ extract/binance.py::fetch_perp_metrics()
│  ├─ clients/binance.py::funding_rate_history() → 资金费率
│  ├─ clients/binance.py::open_interest_statistics() → 持仓量
│  └─ clients/binance.py::long_short_ratio() → 多空比
└─ extract/okx.py::fetch_funding_rate_history()
   ├─ clients/okx.py::funding_rate_history() → 资金费率
   ├─ clients/okx.py::open_interest_volume() → 持仓量
   └─ clients/okx.py::long_short_account_ratio() → 多空比

保存位置：
├─ data/raw/<exchange>/perp_metrics/dt=2026-03-09/run=<uuid>/*.json
└─ PostgreSQL: stg_perp_metrics 表
```

**获取的数据**:
- 资金费率（Funding Rate）
- 持仓量（Open Interest）
- 多空比（Long/Short Ratio）
- 标记价格（Mark Price）
- 指数价格（Index Price）

---

## 🏗️ 运行时上下文（JobContext）

```python
@dataclass
class JobContext:
    run_id: str              # 唯一运行ID（UUID）
    settings: AppSettings    # 配置信息（API URL、超时等）
    instruments: dict        # 交易对白名单配置
    clients: ClientRegistry  # 所有交易所客户端
    loader: PostgresLoader   # 数据库加载器
    as_of: date             # 快照日期
    backfill_days: int      # 回填天数
    start_dt: datetime      # 开始时间
    end_dt: datetime        # 结束时间
    start_ms: int           # 开始时间戳（毫秒）
    end_ms: int             # 结束时间戳（毫秒）
```

**初始化过程**:
```python
def build_context(as_of, backfill_days):
    # 1. 加载配置
    settings = get_settings()  # 从 .env 读取
    
    # 2. 计算时间窗口
    start_dt, end_dt = compute_window(as_of, backfill_days)
    # 例如: as_of=2026-03-09, backfill_days=1
    # → start_dt = 2026-03-08 00:00:00 UTC
    # → end_dt = 2026-03-09 23:59:59 UTC
    
    # 3. 加载交易对白名单
    instruments = get_instrument_config()  # config/instruments.yml
    
    # 4. 创建所有客户端
    clients = build_clients(settings)
    # → BinanceClient, OkxClient, CoinbaseClient, GateClient
    
    # 5. 创建数据库加载器
    loader = PostgresLoader(settings.postgres_dsn)
    
    return JobContext(...)
```

---

## 📁 数据存储结构

### 本地文件存储（JSON）
```
data/raw/
├── binance/
│   ├── exchange_info/dt=2026-03-09/run=<uuid>/
│   │   ├── spot.json       (27 MB)
│   │   ├── usdm.json       (15 MB)
│   │   └── coinm.json      (12 MB)
│   ├── klines/dt=2026-03-09/run=<uuid>/
│   │   ├── BTCUSDT_1m.json
│   │   ├── BTCUSDT_1h.json
│   │   └── ...
│   └── perp_metrics/dt=2026-03-09/run=<uuid>/
│       ├── funding_rate.json
│       ├── open_interest.json
│       └── long_short_ratio.json
├── okx/
│   ├── instruments/
│   ├── klines/
│   └── funding_rate/
├── coinbase/
│   └── ...
└── gate/
    └── ...
```

### PostgreSQL 数据库表
```sql
-- 原始请求日志
raw_ingestion_log (
    id, run_id, exchange, endpoint,
    market_type, symbol, fetched_at,
    file_path, record_count
)

-- 交易对信息
stg_instruments (
    exchange, market_type, symbol_native,
    symbol_unified, base_asset, quote_asset,
    instrument_type, is_supported, snapshot_date
)

-- K线数据
stg_ohlcv (
    exchange, market_type, symbol_native,
    symbol_unified, frequency, timestamp_utc,
    open, high, low, close, volume
)

-- 永续合约指标
stg_perp_metrics (
    exchange, market_type, symbol_native,
    symbol_unified, timestamp_utc,
    funding_rate, open_interest, long_short_ratio,
    index_price, mark_price
)
```

---

## 🔄 完整数据流向

```
┌─────────────────────────────────────────────────────────────┐
│  命令: python3 -m jobs.snapshot_all --as-of 2026-03-09     │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────────┐
│  1. 解析参数 + 构建上下文 (jobs/runtime.py)                  │
│     - 生成 run_id (UUID)                                    │
│     - 计算时间窗口 [2026-03-08 ~ 2026-03-09]                │
│     - 初始化所有客户端                                      │
│     - 连接数据库                                            │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────────┐
│  2. 执行三阶段快照 (jobs/workflows.py)                      │
│     ├─ 阶段1: run_snapshot_exchange_info()                  │
│     ├─ 阶段2: run_snapshot_klines()                         │
│     └─ 阶段3: run_snapshot_perp_metrics()                   │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────────┐
│  3. 每个阶段的数据流                                         │
│     ┌───────────────────────────────────────────────────┐  │
│     │  extract/*.py  →  clients/*.py  →  交易所 API     │  │
│     │  (数据提取)      (HTTP调用)      (真实数据)        │  │
│     └───────────────────────────────────────────────────┘  │
│              ↓                                              │
│     ┌───────────────────────────────────────────────────┐  │
│     │  normalize/mappers.py                              │  │
│     │  (数据标准化: JSON → NormalizedInstrument/OHLCV)  │  │
│     └───────────────────────────────────────────────────┘  │
│              ↓                                              │
│     ┌───────────────────────────────────────────────────┐  │
│     │  保存到两个位置:                                    │  │
│     │  ├─ load/raw_store.py → data/raw/*.json (原始)    │  │
│     │  └─ load/db.py → PostgreSQL (标准化)              │  │
│     └───────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────────┐
│  4. 返回汇总结果                                             │
│     {                                                       │
│       "run_id": "uuid-xxx",                                 │
│       "exchange_info": {"instrument_rows": 50},             │
│       "klines": {"ohlcv_rows": 10000, "perp_rows": 5000},   │
│       "perp": {"perp_rows": 3000}                           │
│     }                                                       │
└─────────────────────────────────────────────────────────────┘
```

---

## 💡 使用示例

### 1. 每日增量更新（推荐）
```bash
python3 -m jobs.snapshot_all --as-of 2026-03-09 --backfill-days 1
```
- 获取最近1天的数据
- 适合每天定时运行

### 2. 首次历史数据加载
```bash
python3 -m jobs.snapshot_all --as-of 2026-03-09 --backfill-days 30
```
- 获取最近30天的历史数据
- 适合首次部署或补数据

### 3. 指定交易所
```bash
python3 -m jobs.snapshot_klines --exchange binance --as-of 2026-03-09
```
- 只获取 Binance 的K线数据

### 4. 指定时间周期
```bash
python3 -m jobs.snapshot_klines --interval 1h --as-of 2026-03-09
```
- 只获取1小时K线数据

---

## ⚙️ 配置要求

运行前需要配置 `.env` 文件：

```bash
# 数据库连接（必需）
POSTGRES_DSN=postgresql://user:pass@localhost:5432/db_name

# 日志级别
LOG_LEVEL=INFO

# 数据保存路径
RAW_BASE_DIR=data/raw

# API超时和重试
REQUEST_TIMEOUT_SECONDS=30
REQUEST_MAX_RETRIES=4
```

---

## 📈 典型输出示例

```python
{
    "run_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "exchange_info": {
        "run_id": "a1b2c3d4...",
        "spot_exchanges": ["coinbase", "gate"],
        "instrument_rows": 52,      # 52个交易对
        "raw_files": 12             # 12个原始JSON文件
    },
    "klines": {
        "run_id": "a1b2c3d4...",
        "ohlcv_rows": 15420,        # 15420条K线数据
        "perp_rows": 3200,          # 3200条永续合约数据
        "raw_files": 156            # 156个JSON文件
    },
    "perp": {
        "run_id": "a1b2c3d4...",
        "spot_exchanges": ["coinbase", "gate"],
        "perp_rows": 2800,          # 2800条资金费率等指标
        "raw_files": 24             # 24个JSON文件
    }
}
```

---

## 🎯 总结

**这个命令做了什么？**
1. ✅ 从4个交易所（Binance、OKX、Coinbase、Gate.io）获取数据
2. ✅ 获取交易对信息、K线数据、永续合约指标
3. ✅ 保存原始JSON到本地文件
4. ✅ 保存标准化数据到PostgreSQL数据库
5. ✅ 支持幂等操作（重复运行不会重复）

**核心价值**：
- 🔥 一条命令完成所有数据采集
- 🔥 自动化、可重复、可追溯
- 🔥 适合定时任务（cron）
- 🔥 数据完整保留（原始+标准化）
