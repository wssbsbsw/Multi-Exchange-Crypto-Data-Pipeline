from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from clients.binance import BinanceClient
from extract.common import interval_to_millis
from extract.types import RawPayloadEnvelope
from normalize.mappers import (
    normalize_binance_exchange_info,
    normalize_binance_funding,
    normalize_binance_klines,
    normalize_binance_long_short,
    normalize_binance_open_interest,
    normalize_iso_index_price,
    symbol_map,
)
from normalize.schemas import NormalizedInstrument, NormalizedOHLCV, NormalizedPerpMetric


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def fetch_exchange_information(
    client: BinanceClient,
    config: dict[str, Any],
    snapshot_date,
) -> tuple[list[NormalizedInstrument], list[RawPayloadEnvelope]]:
    raw: list[RawPayloadEnvelope] = []
    records: list[NormalizedInstrument] = []

    for market_type in ("spot", "usdm", "coinm"):
        payload = client.exchange_info(market_type)
        raw.append(
            RawPayloadEnvelope(
                exchange="binance",
                endpoint="exchange_info",
                market_type=market_type,
                symbol=None,
                fetched_at=_utcnow(),
                payload=payload,
            )
        )

        records.extend(
            normalize_binance_exchange_info(
                market_type=market_type,
                payload=payload,
                config_map=symbol_map(config, "binance", market_type),
                snapshot_date=snapshot_date,
            )
        )

    return records, raw


def fetch_klines_and_index_price(
    client: BinanceClient,
    config: dict[str, Any],
    start_ms: int,
    end_ms: int,
    intervals: tuple[str, ...] = ("1m", "1h"),
) -> tuple[list[NormalizedOHLCV], list[NormalizedPerpMetric], list[RawPayloadEnvelope]]:
    ohlcv: list[NormalizedOHLCV] = []
    perp_metrics: list[NormalizedPerpMetric] = []
    raw: list[RawPayloadEnvelope] = []

    for market_type in ("spot", "usdm", "coinm"):
        for cfg in config.get("binance", {}).get(market_type, []):
            symbol = cfg["symbol"]
            unified_symbol = cfg["unified_symbol"]
            pair = cfg.get("pair", symbol)

            for interval in intervals:
                interval_ms = interval_to_millis(interval)
                cursor = start_ms
                while cursor <= end_ms:
                    rows = client.klines(
                        market_type=market_type,
                        symbol=symbol,
                        interval=interval,
                        start_time_ms=cursor,
                        end_time_ms=end_ms,
                    )
                    raw.append(
                        RawPayloadEnvelope(
                            exchange="binance",
                            endpoint="kline",
                            market_type=market_type,
                            symbol=symbol,
                            fetched_at=_utcnow(),
                            payload=rows,
                        )
                    )
                    if not rows:
                        break
                    ohlcv.extend(
                        normalize_binance_klines(
                            market_type=market_type,
                            symbol=symbol,
                            interval=interval,
                            rows=rows,
                            unified_symbol=unified_symbol,
                            endpoint="kline",
                        )
                    )
                    last_open = int(rows[-1][0])
                    next_cursor = last_open + interval_ms
                    if next_cursor <= cursor:
                        break
                    cursor = next_cursor
                    if len(rows) < 1000:
                        break

                if market_type in {"usdm", "coinm"}:
                    cursor = start_ms
                    while cursor <= end_ms:
                        rows = client.index_price_klines(
                            market_type=market_type,
                            pair=pair,
                            interval=interval,
                            start_time_ms=cursor,
                            end_time_ms=end_ms,
                        )
                        raw.append(
                            RawPayloadEnvelope(
                                exchange="binance",
                                endpoint="index_price_kline",
                                market_type=market_type,
                                symbol=symbol,
                                fetched_at=_utcnow(),
                                payload=rows,
                            )
                        )
                        if not rows:
                            break
                        perp_metrics.extend(
                            normalize_iso_index_price(
                                exchange="binance",
                                market_type=market_type,
                                symbol=symbol,
                                rows=rows,
                                unified_symbol=unified_symbol,
                                interval=interval,
                                endpoint="index_price_kline",
                            )
                        )
                        last_open = int(rows[-1][0])
                        next_cursor = last_open + interval_ms
                        if next_cursor <= cursor:
                            break
                        cursor = next_cursor
                        if len(rows) < 1000:
                            break

    return ohlcv, perp_metrics, raw


def fetch_perp_metrics(
    client: BinanceClient,
    config: dict[str, Any],
    start_ms: int,
    end_ms: int,
) -> tuple[list[NormalizedPerpMetric], list[RawPayloadEnvelope]]:
    records: list[NormalizedPerpMetric] = []
    raw: list[RawPayloadEnvelope] = []

    for market_type in ("usdm", "coinm"):
        for cfg in config.get("binance", {}).get(market_type, []):
            symbol = cfg["symbol"]
            pair = cfg.get("pair")
            unified_symbol = cfg["unified_symbol"]

            funding_rows = client.funding_rate_history(
                market_type=market_type,
                symbol=symbol,
                start_time_ms=start_ms,
                end_time_ms=end_ms,
            )
            raw.append(
                RawPayloadEnvelope(
                    exchange="binance",
                    endpoint="funding_rate_history",
                    market_type=market_type,
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=funding_rows,
                )
            )
            records.extend(
                normalize_binance_funding(
                    market_type=market_type,
                    symbol=symbol,
                    rows=funding_rows,
                    unified_symbol=unified_symbol,
                )
            )

            oi_rows = client.open_interest_statistics(
                market_type=market_type,
                symbol=symbol,
                pair=pair,
                period="1h",
                start_time_ms=start_ms,
                end_time_ms=end_ms,
            )
            raw.append(
                RawPayloadEnvelope(
                    exchange="binance",
                    endpoint="open_interest_statistics",
                    market_type=market_type,
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=oi_rows,
                )
            )
            records.extend(
                normalize_binance_open_interest(
                    market_type=market_type,
                    symbol=symbol,
                    rows=oi_rows,
                    unified_symbol=unified_symbol,
                )
            )

            ratio_rows = client.long_short_ratio(
                market_type=market_type,
                symbol=symbol,
                pair=pair,
                period="1h",
                start_time_ms=start_ms,
                end_time_ms=end_ms,
            )
            raw.append(
                RawPayloadEnvelope(
                    exchange="binance",
                    endpoint="long_short_ratio",
                    market_type=market_type,
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=ratio_rows,
                )
            )
            records.extend(
                normalize_binance_long_short(
                    market_type=market_type,
                    symbol=symbol,
                    rows=ratio_rows,
                    unified_symbol=unified_symbol,
                )
            )

    return records, raw
