from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from clients.coinbase import CoinbaseClient
from extract.common import iter_windows
from extract.types import RawPayloadEnvelope
from normalize.mappers import (
    normalize_coinbase_candles,
    normalize_coinbase_derivatives_instruments,
    normalize_coinbase_funding,
    normalize_coinbase_products,
    symbol_map,
)
from normalize.schemas import (
    NormalizedInstrument,
    NormalizedOHLCV,
    NormalizedPerpMetric,
)


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def fetch_products(
    client: CoinbaseClient,
    config: dict[str, Any],
    snapshot_date,
) -> tuple[list[NormalizedInstrument], list[RawPayloadEnvelope]]:
    raw: list[RawPayloadEnvelope] = []
    products = client.products()
    raw.append(
        RawPayloadEnvelope(
            exchange="coinbase",
            endpoint="products",
            market_type="spot",
            symbol=None,
            fetched_at=_utcnow(),
            payload=products,
        )
    )

    instruments = normalize_coinbase_products(
        payload=products,
        config_map=symbol_map(config, "coinbase", "spot"),
        snapshot_date=snapshot_date,
    )
    return instruments, raw


def fetch_derivatives_instruments(
    client: CoinbaseClient,
    config: dict[str, Any],
    snapshot_date,
) -> tuple[list[NormalizedInstrument], list[RawPayloadEnvelope]]:
    derivatives_map = symbol_map(config, "coinbase", "derivatives")
    if not derivatives_map or not client.derivatives_enabled:
        return [], []

    payload = client.derivatives_instruments(symbols=list(derivatives_map))
    raw = [
        RawPayloadEnvelope(
            exchange="coinbase",
            endpoint="derivatives_instruments",
            market_type="derivatives",
            symbol=None,
            fetched_at=_utcnow(),
            payload=payload,
        )
    ]
    instruments = normalize_coinbase_derivatives_instruments(
        payload=payload,
        config_map=derivatives_map,
        snapshot_date=snapshot_date,
    )
    return instruments, raw


def fetch_spot_data(
    client: CoinbaseClient,
    config: dict[str, Any],
    start: datetime,
    end: datetime,
    intervals: tuple[str, ...] = ("1m", "1h"),
) -> tuple[
    list[NormalizedInstrument],
    list[NormalizedOHLCV],
    list[NormalizedPerpMetric],
    list[RawPayloadEnvelope],
]:
    instruments, raw = fetch_products(
        client=client, config=config, snapshot_date=start.date()
    )

    granularity_map = {"1m": 60, "1h": 3600}
    ohlcv: list[NormalizedOHLCV] = []
    spot_map = symbol_map(config, "coinbase", "spot")

    for symbol, cfg in spot_map.items():
        for interval in intervals:
            granularity = granularity_map[interval]
            step = timedelta(seconds=granularity * 300)
            for window in iter_windows(start, end, step=step):
                candles = client.candles(
                    product_id=symbol,
                    granularity_seconds=granularity,
                    start_iso=window.start.isoformat(),
                    end_iso=window.end.isoformat(),
                )
                raw.append(
                    RawPayloadEnvelope(
                        exchange="coinbase",
                        endpoint="candles",
                        market_type="spot",
                        symbol=symbol,
                        fetched_at=_utcnow(),
                        payload=candles,
                    )
                )
                ohlcv.extend(
                    normalize_coinbase_candles(
                        symbol=symbol,
                        rows=candles,
                        unified_symbol=cfg["unified_symbol"],
                        interval=interval,
                    )
                )

    # Coinbase spot has no perpetual metrics in this staging model.
    perp_metrics: list[NormalizedPerpMetric] = []

    return instruments, ohlcv, perp_metrics, raw


def fetch_funding_rate_history(
    client: CoinbaseClient,
    config: dict[str, Any],
    start: datetime,
    end: datetime,
) -> tuple[list[NormalizedPerpMetric], list[RawPayloadEnvelope]]:
    derivatives_map = symbol_map(config, "coinbase", "derivatives")
    if not derivatives_map or not client.derivatives_enabled:
        return [], []

    raw: list[RawPayloadEnvelope] = []
    records: list[NormalizedPerpMetric] = []
    current = start.date()
    end_date = end.date()

    while current <= end_date:
        trading_session_date = current.isoformat()
        for symbol, cfg in derivatives_map.items():
            funding_rows = client.funding_rate_history(
                symbol=symbol,
                trading_session_date=trading_session_date,
            )
            raw.append(
                RawPayloadEnvelope(
                    exchange="coinbase",
                    endpoint="funding_rate_history",
                    market_type="derivatives",
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=funding_rows,
                )
            )
            filtered_rows = []
            for row in funding_rows:
                event_time = row.get("event_time")
                if not event_time:
                    continue
                event_dt = datetime.fromisoformat(event_time.replace("Z", "+00:00"))
                if start <= event_dt <= end:
                    filtered_rows.append(row)
            records.extend(
                normalize_coinbase_funding(
                    symbol=symbol,
                    rows=filtered_rows,
                    unified_symbol=cfg["unified_symbol"],
                )
            )
        current += timedelta(days=1)

    return records, raw
