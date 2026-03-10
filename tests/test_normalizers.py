from datetime import date

from normalize.mappers import (
    normalize_binance_funding,
    normalize_binance_exchange_info,
    normalize_binance_klines,
    normalize_coinbase_candles,
    normalize_coinbase_derivatives_instruments,
    normalize_coinbase_funding,
    normalize_gate_contract_stats,
    normalize_gate_funding,
    normalize_gate_futures_candles,
    normalize_gate_futures_contracts,
    normalize_gate_index_price_candles,
    normalize_okx_funding,
    normalize_okx_long_short,
    normalize_okx_market_candles,
    normalize_okx_mark_price,
    normalize_okx_open_interest,
)


def test_normalize_binance_exchange_info_filters_whitelist():
    payload = {
        "symbols": [
            {"symbol": "BTCUSDT", "status": "TRADING"},
            {"symbol": "ADAUSDT", "status": "TRADING"},
        ]
    }
    cfg = {
        "BTCUSDT": {
            "unified_symbol": "BTC_SPOT_USDT",
            "base_asset": "BTC",
            "quote_asset": "USDT",
        }
    }

    out = normalize_binance_exchange_info("spot", payload, cfg, date(2026, 3, 7))
    assert len(out) == 1
    assert out[0].symbol_native == "BTCUSDT"
    assert out[0].symbol_unified == "BTC_SPOT_USDT"


def test_normalize_binance_klines_maps_fields():
    rows = [[1704067200000, "100", "110", "90", "105", "123.45"]]
    out = normalize_binance_klines(
        market_type="spot",
        symbol="BTCUSDT",
        interval="1m",
        rows=rows,
        unified_symbol="BTC_SPOT_USDT",
        endpoint="kline",
    )
    assert len(out) == 1
    rec = out[0]
    assert rec.open == 100.0
    assert rec.high == 110.0
    assert rec.low == 90.0
    assert rec.close == 105.0
    assert rec.volume == 123.45


def test_normalize_okx_funding_maps_timestamp_and_rate():
    rows = [
        {"fundingTime": "1704067200000", "fundingRate": "0.0001"},
        {"fundingTime": "1704096000000", "fundingRate": "0.0002"},
    ]
    out = normalize_okx_funding(
        symbol="BTC-USDT-SWAP",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    assert len(out) == 2
    assert out[0].funding_rate == 0.0001
    assert out[0].funding_rate_type == "periodic_fraction"
    assert out[0].funding_rate_interval_hours == 8


def test_normalize_binance_funding_adds_rate_metadata():
    rows = [
        {"fundingTime": "1704067200000", "fundingRate": "0.0001", "markPrice": "50000"},
        {
            "fundingTime": "1704096000000",
            "fundingRate": "0.00012",
            "markPrice": "50100",
        },
    ]
    out = normalize_binance_funding(
        market_type="usdm",
        symbol="BTCUSDT",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    assert len(out) == 2
    assert out[0].funding_rate_type == "periodic_fraction"
    assert out[0].funding_rate_interval_hours == 8


def test_normalize_coinbase_candles_maps_order():
    rows = [[1704067200, "99", "111", "100", "110", "500"]]
    out = normalize_coinbase_candles(
        symbol="BTC-USD",
        rows=rows,
        unified_symbol="BTC_SPOT_USD",
        interval="1m",
    )
    assert len(out) == 1
    rec = out[0]
    assert rec.open == 100.0
    assert rec.high == 111.0
    assert rec.low == 99.0
    assert rec.close == 110.0
    assert rec.volume == 500.0


def test_normalize_coinbase_derivatives_instruments_filters_whitelist():
    payload = [
        {
            "symbol": "BTC-PERP",
            "trading_state": "OPEN",
            "is_perp": True,
        },
        {
            "symbol": "ETH-PERP",
            "trading_state": "CLOSED",
            "is_perp": True,
        },
    ]
    cfg = {
        "BTC-PERP": {
            "unified_symbol": "BTC_PERPETUAL_USD",
            "base_asset": "BTC",
            "quote_asset": "USD",
        }
    }

    out = normalize_coinbase_derivatives_instruments(payload, cfg, date(2026, 3, 7))
    assert len(out) == 1
    assert out[0].symbol_native == "BTC-PERP"
    assert out[0].instrument_type == "PERPETUAL"
    assert out[0].is_supported is True


def test_normalize_coinbase_funding_maps_rate_and_mark_price():
    rows = [
        {
            "event_time": "2026-03-07T08:00:00Z",
            "funding_rate": "0.0001",
            "future_mark_price": "50000.5",
        },
        {
            "event_time": "2026-03-07T16:00:00Z",
            "funding_rate": "0.0002",
            "future_mark_price": "50100.5",
        },
    ]
    out = normalize_coinbase_funding(
        symbol="BTC-PERP",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USD",
    )
    assert len(out) == 2
    assert out[0].funding_rate == 0.0001
    assert out[0].mark_price == 50000.5
    assert out[0].funding_rate_type == "periodic_fraction"
    assert out[0].funding_rate_interval_hours == 8


def test_normalize_okx_market_candles_maps_volume():
    rows = [["1704067200000", "100", "110", "90", "105", "123.45", "0", "0", "1"]]
    out = normalize_okx_market_candles(
        symbol="BTC-USDT-SWAP",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
        interval="1h",
    )
    assert len(out) == 1
    assert out[0].volume == 123.45
    assert out[0].close == 105.0


def test_normalize_okx_open_interest_and_long_short():
    oi_rows = [["1704067200000", "2912532443.0589", "272178831.9192"]]
    ls_rows = [["1704067200000", "1.81"]]

    oi_out = normalize_okx_open_interest(
        symbol="BTC-USDT-SWAP",
        rows=oi_rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    ls_out = normalize_okx_long_short(
        symbol="BTC-USDT-SWAP",
        rows=ls_rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )

    assert len(oi_out) == 1
    assert len(ls_out) == 1
    assert oi_out[0].open_interest == 2912532443.0589
    assert ls_out[0].long_short_ratio == 1.81


def test_normalize_okx_mark_price():
    rows = [["1704067200000", "100", "110", "90", "105", "1"]]
    out = normalize_okx_mark_price(
        symbol="BTC-USDT-SWAP",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    assert len(out) == 1
    assert out[0].mark_price == 105.0


def test_normalize_gate_futures_contracts_filters_whitelist():
    payload = [
        {"name": "BTC_USDT", "in_delisting": False},
        {"name": "DOGE_USDT", "in_delisting": False},
    ]
    cfg = {
        "BTC_USDT": {
            "unified_symbol": "BTC_PERPETUAL_USDT",
            "base_asset": "BTC",
            "quote_asset": "USDT",
        }
    }
    out = normalize_gate_futures_contracts(payload, cfg, date(2026, 3, 7))
    assert len(out) == 1
    assert out[0].instrument_type == "PERPETUAL"
    assert out[0].symbol_native == "BTC_USDT"


def test_normalize_gate_futures_candles_maps_fields():
    rows = [
        {"t": 1704067200, "o": "100", "h": "110", "l": "90", "c": "105", "v": 12345}
    ]
    out = normalize_gate_futures_candles(
        symbol="BTC_USDT",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
        interval="1h",
    )
    assert len(out) == 1
    assert out[0].open == 100.0
    assert out[0].volume == 12345.0


def test_normalize_gate_funding_maps_rate_metadata():
    rows = [{"t": 1704067200, "r": "0.0001"}, {"t": 1704096000, "r": "0.0002"}]
    out = normalize_gate_funding(
        symbol="BTC_USDT",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    assert len(out) == 2
    assert out[0].funding_rate == 0.0001
    assert out[0].funding_rate_interval_hours == 8


def test_normalize_gate_contract_stats_maps_oi_and_ratio():
    rows = [
        {
            "time": 1704067200,
            "open_interest": 1000,
            "open_interest_usd": 2500000,
            "lsr_account": 1.5,
            "mark_price": 50000,
        }
    ]
    out = normalize_gate_contract_stats(
        symbol="BTC_USDT",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    assert len(out) == 1
    assert out[0].open_interest == 2500000.0
    assert out[0].long_short_ratio == 1.5
    assert out[0].mark_price == 50000.0


def test_normalize_gate_index_price_candles_maps_close_to_index_price():
    rows = [{"t": 1704067200, "o": "100", "h": "110", "l": "90", "c": "105"}]
    out = normalize_gate_index_price_candles(
        symbol="BTC_USDT",
        rows=rows,
        unified_symbol="BTC_PERPETUAL_USDT",
    )
    assert len(out) == 1
    assert out[0].index_price == 105.0
    assert out[0].source_endpoint == "futures_index_candlesticks"
