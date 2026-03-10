#!/usr/bin/env python3
"""验证是否使用真实API，并展示数据保存位置"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from clients.binance import BinanceClient
from clients.http import HttpClient


def verify_real_api():
    """验证使用的是真实API"""
    print("=" * 70)
    print("验证使用真实 API（非模拟数据）")
    print("=" * 70)

    # 创建客户端
    http = HttpClient(
        base_url="https://api.binance.com",
        timeout_seconds=10,
        max_retries=1,
        backoff_seconds=0.5,
    )
    client = BinanceClient(spot=http, usdm=http, coinm=http)

    # 1. 获取实时价格
    print("\n【1】获取 BTCUSDT 实时K线数据（最近1分钟）")
    print("-" * 70)
    now = datetime.now(tz=timezone.utc)
    start_ms = int((now.timestamp() - 60) * 1000)
    end_ms = int(now.timestamp() * 1000)

    klines = client.klines(
        market_type="spot",
        symbol="BTCUSDT",
        interval="1m",
        start_time_ms=start_ms,
        end_time_ms=end_ms,
        limit=1,
    )

    if klines:
        kline = klines[0]
        print(f"时间戳: {datetime.fromtimestamp(kline[0] / 1000, tz=timezone.utc)}")
        print(f"开盘价: ${kline[1]}")
        print(f"最高价: ${kline[2]}")
        print(f"最低价: ${kline[3]}")
        print(f"收盘价: ${kline[4]}")
        print(f"成交量: {kline[5]} BTC")
        print(f"\n✅ 这是真实的市场数据！")

    # 2. 获取交易对信息（显示动态数据）
    print("\n【2】获取 Binance 现货交易对信息")
    print("-" * 70)
    info = client.exchange_info("spot")

    # 找几个热门交易对
    symbols_to_check = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    for symbol_data in info["symbols"]:
        if symbol_data["symbol"] in symbols_to_check:
            print(f"\n交易对: {symbol_data['symbol']}")
            print(f"  状态: {symbol_data['status']}")
            print(f"  基础币: {symbol_data['baseAsset']}")
            print(f"  报价币: {symbol_data['quoteAsset']}")

    # 3. 展示原始API响应
    print("\n【3】原始 API 响应示例（前500字符）")
    print("-" * 70)
    print(json.dumps(info, indent=2)[:500] + "...\n")

    print("=" * 70)
    print("✅ 验证通过：使用的是真实的 Binance API！")
    print("=" * 70)


def show_data_flow():
    """说明数据流向和保存位置"""
    print("\n" + "=" * 70)
    print("数据流向和保存位置说明")
    print("=" * 70)

    print("""
┌─────────────────────────────────────────────────────────────────┐
│                      数据流向架构                                │
└─────────────────────────────────────────────────────────────────┘

1️⃣  clients/ 模块（API调用层）
    ├─ clients/binance.py     → 调用 Binance API
    ├─ clients/okx.py         → 调用 OKX API
    ├─ clients/coinbase.py    → 调用 Coinbase API
    └─ clients/gate.py        → 调用 Gate.io API
    ↓
    【返回：原始JSON数据】
    
2️⃣  extract/ 模块（数据提取层）
    ├─ extract/binance.py     → 调用 clients，获取数据
    ├─ extract/okx.py         → 调用 clients，获取数据
    ├─ extract/coinbase.py    → 调用 clients，获取数据
    └─ extract/gate.py        → 调用 clients，获取数据
    ↓
    【返回：NormalizedInstrument, NormalizedOHLCV 等标准化对象】
    
3️⃣  数据存储（两个位置）
    
    A. 本地文件存储（原始JSON）
       data/raw/
       ├─ binance/
       │  ├─ exchange_info/dt=2026-03-09/run=xxx/*.json
       │  └─ klines/dt=2026-03-09/run=xxx/*.json
       ├─ okx/
       ├─ coinbase/
       └─ gate/
    
    B. PostgreSQL 数据库（标准化数据）
       ├─ raw_ingestion_log    → 原始请求日志
       ├─ stg_instruments      → 交易对信息
       ├─ stg_ohlcv           → K线数据
       └─ stg_perp_metrics    → 永续合约指标
    """)

    print("\n" + "=" * 70)
    print("如何运行数据保存任务")
    print("=" * 70)
    print("""
# 1. 运行完整快照（会保存数据到 data/raw 和数据库）
python3 -m jobs.snapshot_all --as-of 2026-03-09 --backfill-days 1

# 2. 只运行K线数据采集
python3 -m jobs.snapshot_klines --as-of 2026-03-09 --backfill-days 1

# 3. 只运行交易对信息采集
python3 -m jobs.snapshot_exchange_info --as-of 2026-03-09
    """)

    print("\n" + "=" * 70)
    print("我刚才的测试（test_clients.py）做了什么？")
    print("=" * 70)
    print("""
✅ 调用了真实的 API（Binance, OKX, Coinbase, Gate.io）
✅ 获取了真实的市场数据
❌ 但没有保存数据到文件或数据库（只是测试API连通性）

如果要保存数据，需要运行 jobs/ 目录下的任务！
    """)


if __name__ == "__main__":
    verify_real_api()
    show_data_flow()
