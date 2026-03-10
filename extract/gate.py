from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from clients.gate import GateClient
from extract.common import iter_windows
from extract.types import RawPayloadEnvelope
from normalize.mappers import (
    normalize_gate_candles,
    normalize_gate_contract_stats,
    normalize_gate_funding,
    normalize_gate_futures_candles,
    normalize_gate_futures_contracts,
    normalize_gate_index_price_candles,
    normalize_gate_products,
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
    client: GateClient,
    config: dict[str, Any],
    snapshot_date,
) -> tuple[list[NormalizedInstrument], list[RawPayloadEnvelope]]:
    raw: list[RawPayloadEnvelope] = []
    products = client.products()
    raw.append(
        RawPayloadEnvelope(
            exchange="gate",
            endpoint="products",
            market_type="spot",
            symbol=None,
            fetched_at=_utcnow(),
            payload=products,
        )
    )

    instruments = normalize_gate_products(
        payload=products,
        config_map=symbol_map(config, "gate", "spot"),
        snapshot_date=snapshot_date,
    )
    return instruments, raw


def fetch_futures_contracts(
    client: GateClient,
    config: dict[str, Any],
    snapshot_date,
) -> tuple[list[NormalizedInstrument], list[RawPayloadEnvelope]]:
    futures_map = symbol_map(config, "gate", "futures")
    if not futures_map:
        return [], []

    payload = client.futures_contracts(settle="usdt")
    raw = [
        RawPayloadEnvelope(
            exchange="gate",
            endpoint="futures_contracts",
            market_type="futures",
            symbol=None,
            fetched_at=_utcnow(),
            payload=payload,
        )
    ]
    instruments = normalize_gate_futures_contracts(
        payload=payload,
        config_map=futures_map,
        snapshot_date=snapshot_date,
    )
    return instruments, raw


def fetch_spot_data(
    client: GateClient,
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

    interval_seconds = {"1m": 60, "1h": 3600}
    ohlcv: list[NormalizedOHLCV] = []
    spot_map = symbol_map(config, "gate", "spot")

    for symbol, cfg in spot_map.items():
        for interval in intervals:
            seconds = interval_seconds[interval]
            step = timedelta(seconds=seconds * 900)
            for window in iter_windows(start, end, step=step):
                candles = client.candles(
                    currency_pair=symbol,
                    interval=interval,
                    from_epoch_s=int(window.start.timestamp()),
                    to_epoch_s=max(
                        int(window.start.timestamp()),
                        int(window.end.timestamp()) - 1,
                    ),
                    limit=1000,
                )
                raw.append(
                    RawPayloadEnvelope(
                        exchange="gate",
                        endpoint="candlesticks",
                        market_type="spot",
                        symbol=symbol,
                        fetched_at=_utcnow(),
                        payload=candles,
                    )
                )
                ohlcv.extend(
                    normalize_gate_candles(
                        symbol=symbol,
                        rows=candles,
                        unified_symbol=cfg["unified_symbol"],
                        interval=interval,
                    )
                )

    perp_metrics: list[NormalizedPerpMetric] = []

    return instruments, ohlcv, perp_metrics, raw


def fetch_futures_data(
    client: GateClient,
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
    instruments, raw = fetch_futures_contracts(
        client=client,
        config=config,
        snapshot_date=start.date(),
    )
    interval_seconds = {"1m": 60, "1h": 3600}
    ohlcv: list[NormalizedOHLCV] = []
    perp_metrics: list[NormalizedPerpMetric] = []
    futures_map = symbol_map(config, "gate", "futures")

    for symbol, cfg in futures_map.items():
        for interval in intervals:
            seconds = interval_seconds[interval]
            step = timedelta(seconds=seconds * 900)
            for window in iter_windows(start, end, step=step):
                candles = client.futures_candlesticks(
                    contract=symbol,
                    interval=interval,
                    from_epoch_s=int(window.start.timestamp()),
                    to_epoch_s=max(
                        int(window.start.timestamp()),
                        int(window.end.timestamp()) - 1,
                    ),
                    settle="usdt",
                )
                raw.append(
                    RawPayloadEnvelope(
                        exchange="gate",
                        endpoint="futures_candlesticks",
                        market_type="futures",
                        symbol=symbol,
                        fetched_at=_utcnow(),
                        payload=candles,
                    )
                )
                ohlcv.extend(
                    normalize_gate_futures_candles(
                        symbol=symbol,
                        rows=candles,
                        unified_symbol=cfg["unified_symbol"],
                        interval=interval,
                    )
                )

                index_rows = client.futures_candlesticks(
                    contract=f"index_{symbol}",
                    interval=interval,
                    from_epoch_s=int(window.start.timestamp()),
                    to_epoch_s=max(
                        int(window.start.timestamp()),
                        int(window.end.timestamp()) - 1,
                    ),
                    settle="usdt",
                )
                raw.append(
                    RawPayloadEnvelope(
                        exchange="gate",
                        endpoint="futures_index_candlesticks",
                        market_type="futures",
                        symbol=symbol,
                        fetched_at=_utcnow(),
                        payload=index_rows,
                    )
                )
                perp_metrics.extend(
                    normalize_gate_index_price_candles(
                        symbol=symbol,
                        rows=index_rows,
                        unified_symbol=cfg["unified_symbol"],
                    )
                )

    return instruments, ohlcv, perp_metrics, raw


def fetch_futures_perp_metrics(
    client: GateClient,
    config: dict[str, Any],
    start: datetime,
    end: datetime,
) -> tuple[list[NormalizedPerpMetric], list[RawPayloadEnvelope]]:
    futures_map = symbol_map(config, "gate", "futures")
    if not futures_map:
        return [], []

    raw: list[RawPayloadEnvelope] = []
    records: list[NormalizedPerpMetric] = []

    for symbol, cfg in futures_map.items():
        funding_rows = client.futures_funding_rate(
            contract=symbol, settle="usdt", limit=1000
        )
        raw.append(
            RawPayloadEnvelope(
                exchange="gate",
                endpoint="futures_funding_rate",
                market_type="futures",
                symbol=symbol,
                fetched_at=_utcnow(),
                payload=funding_rows,
            )
        )
        filtered_funding = [
            row
            for row in funding_rows
            if start.timestamp() <= int(row.get("t") or 0) <= end.timestamp()
        ]
        records.extend(
            normalize_gate_funding(
                symbol=symbol,
                rows=filtered_funding,
                unified_symbol=cfg["unified_symbol"],
            )
        )

        stats_rows = client.futures_contract_stats(
            contract=symbol,
            interval="1h",
            from_epoch_s=int(start.timestamp()),
            to_epoch_s=int(end.timestamp()),
            settle="usdt",
        )
        raw.append(
            RawPayloadEnvelope(
                exchange="gate",
                endpoint="futures_contract_stats",
                market_type="futures",
                symbol=symbol,
                fetched_at=_utcnow(),
                payload=stats_rows,
            )
        )
        records.extend(
            normalize_gate_contract_stats(
                symbol=symbol,
                rows=stats_rows,
                unified_symbol=cfg["unified_symbol"],
            )
        )

    return records, raw
