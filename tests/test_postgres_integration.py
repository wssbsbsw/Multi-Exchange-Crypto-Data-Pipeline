import os
from datetime import date, datetime, timezone

import pytest

from load.db import PostgresLoader
from normalize.schemas import NormalizedInstrument, NormalizedOHLCV, NormalizedPerpMetric


@pytest.mark.integration
def test_postgres_upsert_idempotency():
    dsn = os.getenv("TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("TEST_POSTGRES_DSN is not set")

    loader = PostgresLoader(dsn)
    loader.init_schema()

    instrument = NormalizedInstrument(
        exchange="binance",
        market_type="spot",
        symbol_native="BTCUSDT",
        symbol_unified="BTC_SPOT_USDT",
        base_asset="BTC",
        quote_asset="USDT",
        instrument_type="SPOT",
        is_supported=True,
        snapshot_date=date(2026, 3, 7),
        raw_payload={"symbol": "BTCUSDT"},
    )

    ohlcv = NormalizedOHLCV(
        exchange="binance",
        market_type="spot",
        symbol_native="BTCUSDT",
        symbol_unified="BTC_SPOT_USDT",
        frequency="1m",
        timestamp_utc=datetime(2026, 3, 7, 0, 0, tzinfo=timezone.utc),
        open=1.0,
        high=2.0,
        low=0.5,
        close=1.5,
        volume=100,
        source_endpoint="kline",
    )

    perp = NormalizedPerpMetric(
        exchange="binance",
        market_type="usdm",
        symbol_native="BTCUSDT",
        symbol_unified="BTC_PERPETUAL_USDT",
        timestamp_utc=datetime(2026, 3, 7, 0, 0, tzinfo=timezone.utc),
        funding_rate=0.0001,
        open_interest=None,
        long_short_ratio=None,
        index_price=None,
        mark_price=None,
        source_endpoint="funding_rate",
    )

    loader.upsert_stg_instruments([instrument, instrument])
    loader.upsert_stg_ohlcv([ohlcv, ohlcv])
    loader.upsert_stg_perp_metrics([perp, perp])

    with loader.connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM stg_instruments WHERE exchange = 'binance' AND symbol_native = 'BTCUSDT'")
            instrument_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM stg_ohlcv WHERE exchange = 'binance' AND symbol_native = 'BTCUSDT'")
            ohlcv_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM stg_perp_metrics WHERE exchange = 'binance' AND symbol_native = 'BTCUSDT'")
            perp_count = cur.fetchone()[0]

    assert instrument_count == 1
    assert ohlcv_count == 1
    assert perp_count == 1
