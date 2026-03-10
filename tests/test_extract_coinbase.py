from __future__ import annotations

from datetime import datetime, timezone

from extract.coinbase import (
    fetch_derivatives_instruments,
    fetch_funding_rate_history,
)


class StubCoinbaseClient:
    def __init__(self, derivatives_enabled: bool = True) -> None:
        self.derivatives_enabled = derivatives_enabled

    def derivatives_instruments(self, symbols: list[str] | None = None):
        return [
            {
                "symbol": "BTC-PERP",
                "trading_state": "OPEN",
                "is_perp": True,
            },
            {
                "symbol": "ETH-PERP",
                "trading_state": "OPEN",
                "is_perp": True,
            },
        ]

    def funding_rate_history(
        self, symbol: str, trading_session_date: str | None = None
    ):
        if symbol == "BTC-PERP":
            return [
                {
                    "event_time": "2026-03-07T08:00:00Z",
                    "funding_rate": "0.0001",
                    "future_mark_price": "50000",
                },
                {
                    "event_time": "2026-03-08T08:00:00Z",
                    "funding_rate": "0.0002",
                    "future_mark_price": "50100",
                },
            ]
        return []


def test_fetch_derivatives_instruments_skips_without_config_or_auth():
    client = StubCoinbaseClient(derivatives_enabled=False)
    instruments, raw = fetch_derivatives_instruments(
        client=client,
        config={"coinbase": {"derivatives": []}},
        snapshot_date=datetime(2026, 3, 7, tzinfo=timezone.utc).date(),
    )
    assert instruments == []
    assert raw == []


def test_fetch_derivatives_instruments_filters_to_whitelist():
    client = StubCoinbaseClient()
    config = {
        "coinbase": {
            "derivatives": [
                {
                    "symbol": "BTC-PERP",
                    "unified_symbol": "BTC_PERPETUAL_USD",
                    "base_asset": "BTC",
                    "quote_asset": "USD",
                }
            ]
        }
    }

    instruments, raw = fetch_derivatives_instruments(
        client=client,
        config=config,
        snapshot_date=datetime(2026, 3, 7, tzinfo=timezone.utc).date(),
    )

    assert len(instruments) == 1
    assert instruments[0].symbol_native == "BTC-PERP"
    assert len(raw) == 1
    assert raw[0].endpoint == "derivatives_instruments"


def test_fetch_funding_rate_history_filters_to_requested_window():
    client = StubCoinbaseClient()
    config = {
        "coinbase": {
            "derivatives": [
                {
                    "symbol": "BTC-PERP",
                    "unified_symbol": "BTC_PERPETUAL_USD",
                    "base_asset": "BTC",
                    "quote_asset": "USD",
                }
            ]
        }
    }

    records, raw = fetch_funding_rate_history(
        client=client,
        config=config,
        start=datetime(2026, 3, 7, 0, 0, tzinfo=timezone.utc),
        end=datetime(2026, 3, 7, 23, 59, tzinfo=timezone.utc),
    )

    assert len(records) == 1
    assert records[0].funding_rate == 0.0001
    assert len(raw) == 1
    assert raw[0].endpoint == "funding_rate_history"
