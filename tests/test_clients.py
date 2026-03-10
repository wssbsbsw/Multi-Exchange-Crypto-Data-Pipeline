"""clients/ 模块的单元测试"""

from __future__ import annotations

import base64
import pytest
from datetime import datetime, timezone
from typing import cast

from clients.binance import BinanceClient
from clients.okx import OkxClient
from clients.coinbase import CoinbaseClient, CoinbaseDerivativesAuth
from clients.gate import GateClient
from clients.http import HttpClient


class StubHttpClient:
    def __init__(self) -> None:
        self.last_call: dict | None = None

    def get_json(self, path, params=None, headers=None):
        self.last_call = {
            "method": "GET",
            "path": path,
            "params": params,
            "headers": headers,
        }
        return []

    def post_json(self, path, json_body=None, params=None, headers=None):
        self.last_call = {
            "method": "POST",
            "path": path,
            "json_body": json_body,
            "params": params,
            "headers": headers,
        }
        return []


class TestHttpClient:
    """测试 HTTP 客户端基类"""

    def test_init(self):
        """测试初始化"""
        client = HttpClient(
            base_url="https://api.example.com",
            timeout_seconds=30,
            max_retries=3,
            backoff_seconds=1.0,
        )
        assert client.base_url == "https://api.example.com"
        assert client.timeout_seconds == 30

    def test_init_with_trailing_slash(self):
        """测试 URL 末尾斜杠处理"""
        client = HttpClient(
            base_url="https://api.example.com/",
            timeout_seconds=30,
            max_retries=3,
            backoff_seconds=1.0,
        )
        assert client.base_url == "https://api.example.com"

    def test_get_json_success(self):
        """测试成功的 GET 请求"""
        client = HttpClient(
            base_url="https://api.binance.com",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        result = client.get_json("/api/v3/ping")
        assert isinstance(result, dict)
        assert result == {}


class TestBinanceClient:
    """测试 Binance 客户端"""

    @pytest.fixture
    def binance_client(self):
        """创建 Binance 客户端"""
        http = HttpClient(
            base_url="https://api.binance.com",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        usdm = HttpClient(
            base_url="https://fapi.binance.com",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        coinm = HttpClient(
            base_url="https://dapi.binance.com",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        return BinanceClient(spot=http, usdm=usdm, coinm=coinm)

    def test_market_client_spot(self, binance_client):
        """测试现货市场客户端选择"""
        client = binance_client._market_client("spot")
        assert client is binance_client.spot

    def test_market_client_usdm(self, binance_client):
        """测试 USD-M 期货客户端选择"""
        client = binance_client._market_client("usdm")
        assert client is binance_client.usdm

    def test_market_client_coinm(self, binance_client):
        """测试 COIN-M 期货客户端选择"""
        client = binance_client._market_client("coinm")
        assert client is binance_client.coinm

    def test_market_client_invalid(self, binance_client):
        """测试无效市场类型"""
        with pytest.raises(ValueError, match="Unsupported Binance market_type"):
            binance_client._market_client("invalid")

    def test_exchange_info_spot(self, binance_client):
        """测试现货交易对信息"""
        info = binance_client.exchange_info("spot")
        assert "symbols" in info
        assert isinstance(info["symbols"], list)

    def test_klines(self, binance_client):
        """测试K线数据获取"""
        now = datetime.now(tz=timezone.utc)
        start_ms = int((now.timestamp() - 3600) * 1000)
        end_ms = int(now.timestamp() * 1000)

        klines = binance_client.klines(
            market_type="spot",
            symbol="BTCUSDT",
            interval="1m",
            start_time_ms=start_ms,
            end_time_ms=end_ms,
            limit=10,
        )

        assert isinstance(klines, list)
        assert len(klines) > 0
        assert len(klines) <= 10
        # 验证K线数据格式 [open_time, open, high, low, close, volume, ...]
        if klines:
            assert len(klines[0]) >= 6


class TestOkxClient:
    """测试 OKX 客户端"""

    @pytest.fixture
    def okx_client(self):
        """创建 OKX 客户端"""
        http = HttpClient(
            base_url="https://www.okx.com",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        return OkxClient(http)

    def test_instruments(self, okx_client):
        """测试交易对信息"""
        result = okx_client.instruments("SPOT")
        assert "data" in result
        assert isinstance(result["data"], list)

    def test_history_candles(self, okx_client):
        """测试K线数据"""
        now = datetime.now(tz=timezone.utc)
        after = str(int(now.timestamp() * 1000))
        before = str(int((now.timestamp() - 3600) * 1000))

        result = okx_client.history_candles(
            inst_id="BTC-USDT",
            bar="1m",
            before=before,
            after=after,
            limit=10,
        )

        assert "data" in result
        assert isinstance(result["data"], list)

    def test_funding_rate_history(self, okx_client):
        """测试资金费率"""
        now = datetime.now(tz=timezone.utc)
        after = str(int(now.timestamp() * 1000))
        before = str(int((now.timestamp() - 86400) * 1000))

        result = okx_client.funding_rate_history(
            inst_id="BTC-USDT-SWAP",
            before=before,
            after=after,
            limit=10,
        )

        assert "data" in result


class TestCoinbaseClient:
    """测试 Coinbase 客户端"""

    @pytest.fixture
    def coinbase_client(self):
        """创建 Coinbase 客户端"""
        http = HttpClient(
            base_url="https://api.exchange.coinbase.com",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        return CoinbaseClient(http)

    def test_build_derivatives_headers(self):
        secret = base64.b64encode(b"secret-key").decode("utf-8")
        public_http = StubHttpClient()
        derivatives_http = StubHttpClient()
        client = CoinbaseClient(
            cast(HttpClient, public_http),
            derivatives_client=cast(HttpClient, derivatives_http),
            derivatives_auth=CoinbaseDerivativesAuth(
                api_key="key",
                passphrase="pass",
                secret=secret,
            ),
        )

        headers = client._build_derivatives_headers(
            "GET",
            "/rest/funding-rate",
            timestamp="1700000000",
        )

        assert headers["CB-ACCESS-KEY"] == "key"
        assert headers["CB-ACCESS-PASSPHRASE"] == "pass"
        assert headers["CB-ACCESS-TIMESTAMP"] == "1700000000"
        assert headers["CB-ACCESS-SIGN"]

    def test_derivatives_instruments_uses_signed_post(self):
        secret = base64.b64encode(b"secret-key").decode("utf-8")
        public_http = StubHttpClient()
        derivatives_http = StubHttpClient()
        client = CoinbaseClient(
            cast(HttpClient, public_http),
            derivatives_client=cast(HttpClient, derivatives_http),
            derivatives_auth=CoinbaseDerivativesAuth(
                api_key="key",
                passphrase="pass",
                secret=secret,
            ),
        )

        client.derivatives_instruments(symbols=["BTC-PERP"])

        assert derivatives_http.last_call is not None
        assert derivatives_http.last_call["method"] == "POST"
        assert derivatives_http.last_call["path"] == "/rest/instruments"
        assert derivatives_http.last_call["json_body"] == {"symbols": ["BTC-PERP"]}

    def test_funding_rate_history_uses_signed_get(self):
        secret = base64.b64encode(b"secret-key").decode("utf-8")
        public_http = StubHttpClient()
        derivatives_http = StubHttpClient()
        client = CoinbaseClient(
            cast(HttpClient, public_http),
            derivatives_client=cast(HttpClient, derivatives_http),
            derivatives_auth=CoinbaseDerivativesAuth(
                api_key="key",
                passphrase="pass",
                secret=secret,
            ),
        )

        client.funding_rate_history("BTC-PERP", trading_session_date="2026-03-07")

        assert derivatives_http.last_call is not None
        assert derivatives_http.last_call["method"] == "GET"
        assert derivatives_http.last_call["path"] == "/rest/funding-rate"
        assert derivatives_http.last_call["params"] == {
            "symbol": "BTC-PERP",
            "trading_session_date": "2026-03-07",
        }

    def test_products(self, coinbase_client):
        """测试产品列表"""
        products = coinbase_client.products()
        assert isinstance(products, list)
        assert len(products) > 0

    def test_candles(self, coinbase_client):
        """测试K线数据"""
        now = datetime.now(tz=timezone.utc)
        start = now.timestamp() - 3600
        end = now.timestamp()

        candles = coinbase_client.candles(
            product_id="BTC-USD",
            granularity_seconds=60,
            start_iso=datetime.fromtimestamp(start, tz=timezone.utc).isoformat(),
            end_iso=datetime.fromtimestamp(end, tz=timezone.utc).isoformat(),
        )

        assert isinstance(candles, list)


class TestGateClient:
    """测试 Gate.io 客户端"""

    @pytest.fixture
    def gate_client(self):
        """创建 Gate.io 客户端"""
        http = HttpClient(
            base_url="https://api.gateio.ws",
            timeout_seconds=10,
            max_retries=1,
            backoff_seconds=0.5,
        )
        return GateClient(http)

    def test_products(self, gate_client):
        """测试产品列表"""
        products = gate_client.products()
        assert isinstance(products, list)
        assert len(products) > 0

    def test_candles(self, gate_client):
        """测试K线数据"""
        now = datetime.now(tz=timezone.utc)
        from_s = int(now.timestamp() - 3600)
        to_s = int(now.timestamp())

        candles = gate_client.candles(
            currency_pair="BTC_USDT",
            interval="1m",
            from_epoch_s=from_s,
            to_epoch_s=to_s,
            limit=10,
        )

        assert isinstance(candles, list)

    def test_futures_contracts(self, gate_client):
        contracts = gate_client.futures_contracts()
        assert isinstance(contracts, list)
        assert len(contracts) > 0

    def test_futures_funding_rate(self, gate_client):
        funding = gate_client.futures_funding_rate(contract="BTC_USDT", limit=5)
        assert isinstance(funding, list)

    def test_futures_contract_stats(self, gate_client):
        now = datetime.now(tz=timezone.utc)
        stats = gate_client.futures_contract_stats(
            contract="BTC_USDT",
            interval="1h",
            from_epoch_s=int(now.timestamp() - 86400),
            to_epoch_s=int(now.timestamp()),
        )
        assert isinstance(stats, list)

    def test_futures_candlesticks(self, gate_client):
        now = datetime.now(tz=timezone.utc)
        candles = gate_client.futures_candlesticks(
            contract="BTC_USDT",
            interval="1h",
            from_epoch_s=int(now.timestamp() - 86400),
            to_epoch_s=int(now.timestamp()),
        )
        assert isinstance(candles, list)
