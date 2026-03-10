from __future__ import annotations

from datetime import datetime, timezone
from typing import cast

from clients.gate import GateClient
from extract.gate import (
    fetch_futures_contracts,
    fetch_futures_data,
    fetch_futures_perp_metrics,
)


class StubGateClient:
    def futures_contracts(self, settle: str = "usdt"):
        return [
            {"name": "BTC_USDT", "in_delisting": False},
            {"name": "ETH_USDT", "in_delisting": False},
        ]

    def futures_candlesticks(
        self,
        contract: str,
        interval: str,
        from_epoch_s: int,
        to_epoch_s: int,
        settle: str = "usdt",
    ):
        if contract.startswith("index_"):
            return [
                {
                    "t": from_epoch_s,
                    "o": "99",
                    "h": "111",
                    "l": "98",
                    "c": "104",
                }
            ]
        return [
            {
                "t": from_epoch_s,
                "o": "100",
                "h": "110",
                "l": "90",
                "c": "105",
                "v": 1000,
            }
        ]

    def futures_funding_rate(
        self, contract: str, settle: str = "usdt", limit: int = 1000
    ):
        return [
            {"t": 1772803200, "r": "0.0001"},
            {"t": 1772889600, "r": "0.0002"},
        ]

    def futures_contract_stats(
        self,
        contract: str,
        interval: str,
        from_epoch_s: int,
        to_epoch_s: int,
        settle: str = "usdt",
    ):
        return [
            {
                "time": from_epoch_s,
                "open_interest_usd": 2500000,
                "lsr_account": 1.4,
                "mark_price": 50000,
            }
        ]


def _config() -> dict:
    return {
        "gate": {
            "futures": [
                {
                    "symbol": "BTC_USDT",
                    "unified_symbol": "BTC_PERPETUAL_USDT",
                    "base_asset": "BTC",
                    "quote_asset": "USDT",
                }
            ]
        }
    }


def test_fetch_gate_futures_contracts_filters_whitelist():
    instruments, raw = fetch_futures_contracts(
        client=cast(GateClient, StubGateClient()),
        config=_config(),
        snapshot_date=datetime(2026, 3, 7, tzinfo=timezone.utc).date(),
    )
    assert len(instruments) == 1
    assert instruments[0].symbol_native == "BTC_USDT"
    assert raw[0].endpoint == "futures_contracts"


def test_fetch_gate_futures_data_returns_ohlcv():
    instruments, ohlcv, perp, raw = fetch_futures_data(
        client=cast(GateClient, StubGateClient()),
        config=_config(),
        start=datetime(2026, 3, 7, 0, 0, tzinfo=timezone.utc),
        end=datetime(2026, 3, 7, 2, 0, tzinfo=timezone.utc),
        intervals=("1h",),
    )
    assert len(instruments) == 1
    assert len(ohlcv) > 0
    assert len(perp) > 0
    assert perp[0].index_price == 104.0
    assert raw[0].endpoint == "futures_contracts"


def test_fetch_gate_futures_perp_metrics_returns_funding_and_stats():
    records, raw = fetch_futures_perp_metrics(
        client=cast(GateClient, StubGateClient()),
        config=_config(),
        start=datetime(2026, 3, 5, 0, 0, tzinfo=timezone.utc),
        end=datetime(2026, 3, 7, 23, 59, tzinfo=timezone.utc),
    )
    assert len(records) == 3
    assert {row.source_endpoint for row in records} == {
        "futures_contract_stats",
        "futures_funding_rate",
    }
    assert len(raw) == 2
