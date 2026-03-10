#!/usr/bin/env python3
"""演示数据保存流程：获取数据 → 保存到文件"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from clients.binance import BinanceClient
from clients.http import HttpClient


def demo_save_data():
    """演示完整的数据获取和保存流程"""
    print("=" * 70)
    print("演示：获取真实API数据并保存到文件")
    print("=" * 70)

    # 1. 创建客户端
    http = HttpClient(
        base_url="https://api.binance.com",
        timeout_seconds=10,
        max_retries=1,
        backoff_seconds=0.5,
    )
    client = BinanceClient(spot=http, usdm=http, coinm=http)

    # 2. 获取数据
    print("\n【步骤1】从 Binance API 获取数据...")
    print("-" * 70)

    # 获取交易对信息
    exchange_info = client.exchange_info("spot")
    print(f"✅ 获取到 {len(exchange_info['symbols'])} 个交易对")

    # 获取K线数据
    now = datetime.now(tz=timezone.utc)
    start_ms = int((now.timestamp() - 3600) * 1000)  # 1小时前
    end_ms = int(now.timestamp() * 1000)

    klines = client.klines(
        market_type="spot",
        symbol="BTCUSDT",
        interval="1m",
        start_time_ms=start_ms,
        end_time_ms=end_ms,
        limit=60,
    )
    print(f"✅ 获取到 {len(klines)} 条K线数据")

    # 3. 保存到文件（模拟 extract/ 模块的保存逻辑）
    print("\n【步骤2】保存原始数据到 data/raw/ 目录...")
    print("-" * 70)

    # 创建目录
    data_dir = Path("data/raw/binance")
    exchange_dir = data_dir / "exchange_info" / f"dt={now.date()}" / "run=demo"
    klines_dir = data_dir / "klines" / f"dt={now.date()}" / "run=demo"

    exchange_dir.mkdir(parents=True, exist_ok=True)
    klines_dir.mkdir(parents=True, exist_ok=True)

    # 保存交易对信息
    exchange_file = exchange_dir / "spot.json"
    with open(exchange_file, "w", encoding="utf-8") as f:
        json.dump(exchange_info, f, indent=2)
    print(f"✅ 交易对信息保存到: {exchange_file}")
    print(f"   文件大小: {exchange_file.stat().st_size / 1024:.2f} KB")

    # 保存K线数据
    klines_file = klines_dir / "BTCUSDT_1m.json"
    with open(klines_file, "w", encoding="utf-8") as f:
        json.dump(
            {
                "symbol": "BTCUSDT",
                "interval": "1m",
                "data": klines,
                "fetched_at": now.isoformat(),
            },
            f,
            indent=2,
        )
    print(f"✅ K线数据保存到: {klines_file}")
    print(f"   文件大小: {klines_file.stat().st_size / 1024:.2f} KB")

    # 4. 验证保存的数据
    print("\n【步骤3】验证保存的数据...")
    print("-" * 70)

    with open(klines_file, "r") as f:
        saved_data = json.load(f)

    print(f"交易对: {saved_data['symbol']}")
    print(f"时间周期: {saved_data['interval']}")
    print(f"数据条数: {len(saved_data['data'])}")
    print(f"获取时间: {saved_data['fetched_at']}")

    # 显示最新一条K线
    if saved_data["data"]:
        latest = saved_data["data"][-1]
        print(f"\n最新K线数据:")
        print(f"  时间: {datetime.fromtimestamp(latest[0] / 1000, tz=timezone.utc)}")
        print(f"  开盘: ${latest[1]}")
        print(f"  最高: ${latest[2]}")
        print(f"  最低: ${latest[3]}")
        print(f"  收盘: ${latest[4]}")
        print(f"  成交量: {latest[5]} BTC")

    print("\n" + "=" * 70)
    print("✅ 数据保存演示完成！")
    print("=" * 70)

    print("\n【数据存储结构】")
    print("data/raw/")
    print("└── binance/")
    print("    ├── exchange_info/")
    print("    │   └── dt=2026-03-09/")
    print("    │       └── run=demo/")
    print("    │           └── spot.json  (交易对信息)")
    print("    └── klines/")
    print("        └── dt=2026-03-09/")
    print("            └── run=demo/")
    print("                └── BTCUSDT_1m.json  (K线数据)")


if __name__ == "__main__":
    demo_save_data()
