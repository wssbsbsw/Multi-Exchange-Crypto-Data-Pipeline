#!/usr/bin/env python3
"""测试 clients/ 模块的所有 API 客户端"""

from __future__ import annotations

import sys
from datetime import datetime, timezone

from clients.binance import BinanceClient
from clients.okx import OkxClient
from clients.coinbase import CoinbaseClient
from clients.gate import GateClient
from clients.http import HttpClient
from settings import get_settings


def test_http_client():
    """测试 HTTP 客户端基类"""
    print("\n=== 测试 HttpClient 基类 ===")
    try:
        client = HttpClient(
            base_url="https://api.binance.com",
            timeout_seconds=10,
            max_retries=2,
            backoff_seconds=0.5,
        )
        print("✅ HttpClient 初始化成功")
        return client
    except Exception as e:
        print(f"❌ HttpClient 初始化失败: {e}")
        return None


def test_binance_client(settings):
    """测试 Binance 客户端"""
    print("\n=== 测试 Binance 客户端 ===")
    try:
        spot = HttpClient(
            base_url=settings.binance_spot_base_url,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.request_max_retries,
            backoff_seconds=settings.request_backoff_seconds,
        )
        usdm = HttpClient(
            base_url=settings.binance_usdm_base_url,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.request_max_retries,
            backoff_seconds=settings.request_backoff_seconds,
        )
        coinm = HttpClient(
            base_url=settings.binance_coinm_base_url,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.request_max_retries,
            backoff_seconds=settings.request_backoff_seconds,
        )

        client = BinanceClient(spot=spot, usdm=usdm, coinm=coinm)
        print("✅ BinanceClient 初始化成功")

        # 测试现货交易对信息
        print("\n测试获取 Binance 现货交易对信息...")
        info = client.exchange_info("spot")
        symbols_count = len(info.get("symbols", []))
        print(f"✅ 获取到 {symbols_count} 个交易对")

        # 测试K线数据
        print("\n测试获取 Binance K线数据...")
        now = datetime.now(tz=timezone.utc)
        start_ms = int((now.timestamp() - 3600) * 1000)  # 1小时前
        end_ms = int(now.timestamp() * 1000)

        klines = client.klines(
            market_type="spot",
            symbol="BTCUSDT",
            interval="1m",
            start_time_ms=start_ms,
            end_time_ms=end_ms,
            limit=10,
        )
        print(f"✅ 获取到 {len(klines)} 条K线数据")

        # 测试期货资金费率
        print("\n测试获取 Binance USD-M 资金费率...")
        funding = client.funding_rate_history(
            market_type="usdm",
            symbol="BTCUSDT",
            start_time_ms=start_ms - 86400000,  # 1天前
            end_time_ms=end_ms,
            limit=10,
        )
        print(f"✅ 获取到 {len(funding)} 条资金费率数据")

        return True
    except Exception as e:
        print(f"❌ Binance 客户端测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_okx_client(settings):
    """测试 OKX 客户端"""
    print("\n=== 测试 OKX 客户端 ===")
    try:
        http = HttpClient(
            base_url=settings.okx_base_url,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.request_max_retries,
            backoff_seconds=settings.request_backoff_seconds,
        )

        client = OkxClient(http)
        print("✅ OkxClient 初始化成功")

        # 测试交易对信息
        print("\n测试获取 OKX 交易对信息...")
        instruments = client.instruments(inst_type="SPOT")
        data = instruments.get("data", [])
        print(f"✅ 获取到 {len(data)} 个现货交易对")

        # 测试K线数据
        print("\n测试获取 OKX K线数据...")
        now = datetime.now(tz=timezone.utc)
        after = str(int(now.timestamp() * 1000))
        before = str(int((now.timestamp() - 3600) * 1000))

        candles = client.history_candles(
            inst_id="BTC-USDT",
            bar="1m",
            before=before,
            after=after,
            limit=10,
        )
        candle_data = candles.get("data", [])
        print(f"✅ 获取到 {len(candle_data)} 条K线数据")

        # 测试资金费率
        print("\n测试获取 OKX 资金费率...")
        funding = client.funding_rate_history(
            inst_id="BTC-USDT-SWAP",
            before=before,
            after=after,
            limit=10,
        )
        funding_data = funding.get("data", [])
        print(f"✅ 获取到 {len(funding_data)} 条资金费率数据")

        return True
    except Exception as e:
        print(f"❌ OKX 客户端测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_coinbase_client(settings):
    """测试 Coinbase 客户端"""
    print("\n=== 测试 Coinbase 客户端 ===")
    try:
        http = HttpClient(
            base_url=settings.coinbase_base_url,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.request_max_retries,
            backoff_seconds=settings.request_backoff_seconds,
        )

        client = CoinbaseClient(http)
        print("✅ CoinbaseClient 初始化成功")

        # 测试产品列表
        print("\n测试获取 Coinbase 产品列表...")
        products = client.products()
        print(f"✅ 获取到 {len(products)} 个产品")

        # 测试K线数据
        print("\n测试获取 Coinbase K线数据...")
        now = datetime.now(tz=timezone.utc)
        start = now.timestamp() - 3600
        end = now.timestamp()

        candles = client.candles(
            product_id="BTC-USD",
            granularity_seconds=60,
            start_iso=datetime.fromtimestamp(start, tz=timezone.utc).isoformat(),
            end_iso=datetime.fromtimestamp(end, tz=timezone.utc).isoformat(),
        )
        print(f"✅ 获取到 {len(candles)} 条K线数据")

        return True
    except Exception as e:
        print(f"❌ Coinbase 客户端测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_gate_client(settings):
    """测试 Gate.io 客户端"""
    print("\n=== 测试 Gate.io 客户端 ===")
    try:
        http = HttpClient(
            base_url=settings.gate_base_url,
            timeout_seconds=settings.request_timeout_seconds,
            max_retries=settings.request_max_retries,
            backoff_seconds=settings.request_backoff_seconds,
        )

        client = GateClient(http)
        print("✅ GateClient 初始化成功")

        # 测试产品列表
        print("\n测试获取 Gate.io 产品列表...")
        products = client.products()
        print(f"✅ 获取到 {len(products)} 个产品")

        # 测试K线数据
        print("\n测试获取 Gate.io K线数据...")
        now = datetime.now(tz=timezone.utc)
        from_s = int(now.timestamp() - 3600)
        to_s = int(now.timestamp())

        candles = client.candles(
            currency_pair="BTC_USDT",
            interval="1m",
            from_epoch_s=from_s,
            to_epoch_s=to_s,
            limit=10,
        )
        print(f"✅ 获取到 {len(candles)} 条K线数据")

        return True
    except Exception as e:
        print(f"❌ Gate.io 客户端测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def main():
    """运行所有测试"""
    print("=" * 60)
    print("开始测试 clients/ 模块")
    print("=" * 60)

    # 加载配置
    try:
        settings = get_settings()
        print("✅ 配置加载成功")
    except Exception as e:
        print(f"❌ 配置加载失败: {e}")
        sys.exit(1)

    # 测试各个客户端
    results = {
        "Binance": test_binance_client(settings),
        "OKX": test_okx_client(settings),
        "Coinbase": test_coinbase_client(settings),
        "Gate.io": test_gate_client(settings),
    }

    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总:")
    print("=" * 60)
    for name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{name:15s}: {status}")

    # 统计
    passed = sum(results.values())
    total = len(results)
    print(f"\n总计: {passed}/{total} 通过")

    if passed == total:
        print("\n🎉 所有测试通过！")
        sys.exit(0)
    else:
        print(f"\n⚠️  {total - passed} 个测试失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
