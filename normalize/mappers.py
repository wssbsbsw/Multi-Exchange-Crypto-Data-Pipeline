from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, cast

from normalize.schemas import (
    NormalizedInstrument,
    NormalizedOHLCV,
    NormalizedPerpMetric,
)


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    if value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _ms_to_dt(value: Any) -> datetime:
    return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)


def _s_to_dt(value: Any) -> datetime:
    return datetime.fromtimestamp(int(value), tz=timezone.utc)


def _iso_to_dt(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def symbol_map(
    config: dict[str, Any], exchange: str, market_type: str
) -> dict[str, dict[str, Any]]:
    rows = config.get(exchange, {}).get(market_type, [])
    return {row["symbol"]: row for row in rows}


def _infer_funding_interval_hours_from_ms(
    timestamps_ms: list[int],
    default_hours: int | None = None,
) -> int | None:
    unique_sorted = sorted(set(ts for ts in timestamps_ms if ts > 0))
    if len(unique_sorted) < 2:
        return default_hours
    deltas_hours = [
        (unique_sorted[i] - unique_sorted[i - 1]) / 3_600_000.0
        for i in range(1, len(unique_sorted))
        if unique_sorted[i] > unique_sorted[i - 1]
    ]
    if not deltas_hours:
        return default_hours
    # Median-like choice via middle element after sort, rounded to nearest hour.
    deltas_hours.sort()
    mid = deltas_hours[len(deltas_hours) // 2]
    inferred = int(round(mid))
    if inferred <= 0:
        return default_hours
    return inferred


def normalize_binance_exchange_info(
    market_type: str,
    payload: dict[str, Any],
    config_map: dict[str, dict[str, Any]],
    snapshot_date: date,
) -> list[NormalizedInstrument]:
    out: list[NormalizedInstrument] = []
    for row in payload.get("symbols", []):
        symbol = row.get("symbol")
        if symbol not in config_map:
            continue
        cfg = config_map[symbol]
        out.append(
            NormalizedInstrument(
                exchange="binance",
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=cfg["unified_symbol"],
                base_asset=cfg["base_asset"],
                quote_asset=cfg["quote_asset"],
                instrument_type="PERPETUAL"
                if market_type in {"usdm", "coinm"}
                else "SPOT",
                is_supported=True,
                snapshot_date=snapshot_date,
                raw_payload=row,
            )
        )
    return out


def normalize_binance_klines(
    market_type: str,
    symbol: str,
    interval: str,
    rows: list[list[Any]],
    unified_symbol: str,
    endpoint: str,
) -> list[NormalizedOHLCV]:
    out: list[NormalizedOHLCV] = []
    for row in rows:
        out.append(
            NormalizedOHLCV(
                exchange="binance",
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                frequency=interval,
                timestamp_utc=_ms_to_dt(row[0]),
                open=_to_float(row[1]),
                high=_to_float(row[2]),
                low=_to_float(row[3]),
                close=_to_float(row[4]),
                volume=_to_float(row[5] if len(row) > 5 else None),
                source_endpoint=endpoint,
            )
        )
    return out


def normalize_binance_funding(
    market_type: str,
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    funding_times = [int(row.get("fundingTime") or 0) for row in rows]
    interval_hours = _infer_funding_interval_hours_from_ms(
        funding_times, default_hours=8
    )
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="binance",
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row.get("fundingTime")),
                funding_rate=_to_float(row.get("fundingRate")),
                open_interest=None,
                long_short_ratio=None,
                index_price=None,
                mark_price=_to_float(row.get("markPrice")),
                source_endpoint="funding_rate",
                funding_rate_type="periodic_fraction",
                funding_rate_interval_hours=interval_hours,
            )
        )
    return out


def normalize_binance_open_interest(
    market_type: str,
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="binance",
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row.get("timestamp")),
                funding_rate=None,
                open_interest=_to_float(
                    row.get("sumOpenInterest") or row.get("openInterest")
                ),
                long_short_ratio=None,
                index_price=None,
                mark_price=None,
                source_endpoint="open_interest_hist",
            )
        )
    return out


def normalize_binance_long_short(
    market_type: str,
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="binance",
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row.get("timestamp")),
                funding_rate=None,
                open_interest=None,
                long_short_ratio=_to_float(row.get("longShortRatio")),
                index_price=None,
                mark_price=None,
                source_endpoint="global_long_short_ratio",
            )
        )
    return out


def normalize_okx_instruments(
    market_type: str,
    payload: dict[str, Any],
    config_map: dict[str, dict[str, Any]],
    snapshot_date: date,
) -> list[NormalizedInstrument]:
    out: list[NormalizedInstrument] = []
    for row in payload.get("data", []):
        symbol = row.get("instId")
        if symbol not in config_map:
            continue
        cfg = config_map[symbol]
        out.append(
            NormalizedInstrument(
                exchange="okx",
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=cfg["unified_symbol"],
                base_asset=cfg["base_asset"],
                quote_asset=cfg["quote_asset"],
                instrument_type="PERPETUAL" if market_type == "swap" else "SPOT",
                is_supported=True,
                snapshot_date=snapshot_date,
                raw_payload=row,
            )
        )
    return out


def normalize_okx_index_candles(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
    interval: str,
) -> list[NormalizedOHLCV]:
    out: list[NormalizedOHLCV] = []
    for row in rows:
        out.append(
            NormalizedOHLCV(
                exchange="okx",
                market_type="swap",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                frequency=interval.lower(),
                timestamp_utc=_ms_to_dt(row[0]),
                open=_to_float(row[1]),
                high=_to_float(row[2]),
                low=_to_float(row[3]),
                close=_to_float(row[4]),
                volume=None,
                source_endpoint="history_index_candles",
            )
        )
    return out


def normalize_okx_market_candles(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
    interval: str,
) -> list[NormalizedOHLCV]:
    out: list[NormalizedOHLCV] = []
    for row in rows:
        out.append(
            NormalizedOHLCV(
                exchange="okx",
                market_type="swap",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                frequency=interval.lower(),
                timestamp_utc=_ms_to_dt(row[0]),
                open=_to_float(row[1]),
                high=_to_float(row[2]),
                low=_to_float(row[3]),
                close=_to_float(row[4]),
                volume=_to_float(row[5] if len(row) > 5 else None),
                source_endpoint="history_candles",
            )
        )
    return out


def normalize_okx_funding(
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    funding_times = [
        int((row.get("fundingTime") or row.get("ts") or 0)) for row in rows
    ]
    interval_hours = _infer_funding_interval_hours_from_ms(
        funding_times, default_hours=8
    )
    for row in rows:
        timestamp = row.get("fundingTime") or row.get("ts")
        out.append(
            NormalizedPerpMetric(
                exchange="okx",
                market_type="swap",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(timestamp),
                funding_rate=_to_float(
                    row.get("fundingRate") or row.get("realizedRate")
                ),
                open_interest=None,
                long_short_ratio=None,
                index_price=None,
                mark_price=None,
                source_endpoint="funding_rate_history",
                funding_rate_type="periodic_fraction",
                funding_rate_interval_hours=interval_hours,
            )
        )
    return out


def normalize_okx_open_interest(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="okx",
                market_type="swap",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row[0]),
                funding_rate=None,
                open_interest=_to_float(row[1] if len(row) > 1 else None),
                long_short_ratio=None,
                index_price=None,
                mark_price=None,
                source_endpoint="open_interest_volume",
            )
        )
    return out


def normalize_okx_long_short(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="okx",
                market_type="swap",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row[0]),
                funding_rate=None,
                open_interest=None,
                long_short_ratio=_to_float(row[1] if len(row) > 1 else None),
                index_price=None,
                mark_price=None,
                source_endpoint="long_short_account_ratio",
            )
        )
    return out


def normalize_okx_mark_price(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="okx",
                market_type="swap",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row[0]),
                funding_rate=None,
                open_interest=None,
                long_short_ratio=None,
                index_price=None,
                mark_price=_to_float(row[4] if len(row) > 4 else None),
                source_endpoint="history_mark_price_candles",
            )
        )
    return out


def normalize_coinbase_products(
    payload: list[dict[str, Any]],
    config_map: dict[str, dict[str, Any]],
    snapshot_date: date,
) -> list[NormalizedInstrument]:
    out: list[NormalizedInstrument] = []
    for row in payload:
        symbol = row.get("id")
        if symbol not in config_map:
            continue
        cfg = config_map[symbol]
        out.append(
            NormalizedInstrument(
                exchange="coinbase",
                market_type="spot",
                symbol_native=symbol,
                symbol_unified=cfg["unified_symbol"],
                base_asset=cfg["base_asset"],
                quote_asset=cfg["quote_asset"],
                instrument_type="SPOT",
                is_supported=True,
                snapshot_date=snapshot_date,
                raw_payload=row,
            )
        )
    return out


def normalize_coinbase_derivatives_instruments(
    payload: list[dict[str, Any]],
    config_map: dict[str, dict[str, Any]],
    snapshot_date: date,
) -> list[NormalizedInstrument]:
    out: list[NormalizedInstrument] = []
    for row in payload:
        symbol = row.get("symbol")
        if symbol not in config_map:
            continue
        cfg = config_map[symbol]
        out.append(
            NormalizedInstrument(
                exchange="coinbase",
                market_type="derivatives",
                symbol_native=symbol,
                symbol_unified=cfg["unified_symbol"],
                base_asset=cfg["base_asset"],
                quote_asset=cfg["quote_asset"],
                instrument_type="PERPETUAL" if row.get("is_perp") else "FUTURE",
                is_supported=(row.get("trading_state") == "OPEN"),
                snapshot_date=snapshot_date,
                raw_payload=row,
            )
        )
    return out


def normalize_coinbase_candles(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
    interval: str,
) -> list[NormalizedOHLCV]:
    out: list[NormalizedOHLCV] = []
    for row in rows:
        # Coinbase candle format: [time, low, high, open, close, volume]
        out.append(
            NormalizedOHLCV(
                exchange="coinbase",
                market_type="spot",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                frequency=interval,
                timestamp_utc=_s_to_dt(row[0]),
                open=_to_float(row[3]),
                high=_to_float(row[2]),
                low=_to_float(row[1]),
                close=_to_float(row[4]),
                volume=_to_float(row[5]),
                source_endpoint="candles",
            )
        )
    return out


def normalize_coinbase_funding(
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    funding_times_ms = [
        int(_iso_to_dt(cast(str, row["event_time"])).timestamp() * 1000)
        for row in rows
        if row.get("event_time")
    ]
    interval_hours = _infer_funding_interval_hours_from_ms(funding_times_ms)
    for row in rows:
        event_time = row.get("event_time")
        if not event_time:
            continue
        out.append(
            NormalizedPerpMetric(
                exchange="coinbase",
                market_type="derivatives",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_iso_to_dt(event_time),
                funding_rate=_to_float(row.get("funding_rate")),
                open_interest=None,
                long_short_ratio=None,
                index_price=None,
                mark_price=_to_float(row.get("future_mark_price")),
                source_endpoint="funding_rate_history",
                funding_rate_type="periodic_fraction",
                funding_rate_interval_hours=interval_hours,
            )
        )
    return out


def normalize_gate_products(
    payload: list[dict[str, Any]],
    config_map: dict[str, dict[str, Any]],
    snapshot_date: date,
) -> list[NormalizedInstrument]:
    out: list[NormalizedInstrument] = []
    for row in payload:
        symbol = row.get("id")
        if symbol not in config_map:
            continue
        cfg = config_map[symbol]
        out.append(
            NormalizedInstrument(
                exchange="gate",
                market_type="spot",
                symbol_native=symbol,
                symbol_unified=cfg["unified_symbol"],
                base_asset=cfg["base_asset"],
                quote_asset=cfg["quote_asset"],
                instrument_type="SPOT",
                is_supported=True,
                snapshot_date=snapshot_date,
                raw_payload=row,
            )
        )
    return out


def normalize_gate_futures_contracts(
    payload: list[dict[str, Any]],
    config_map: dict[str, dict[str, Any]],
    snapshot_date: date,
) -> list[NormalizedInstrument]:
    out: list[NormalizedInstrument] = []
    for row in payload:
        symbol = row.get("name")
        if symbol not in config_map:
            continue
        cfg = config_map[symbol]
        out.append(
            NormalizedInstrument(
                exchange="gate",
                market_type="futures",
                symbol_native=symbol,
                symbol_unified=cfg["unified_symbol"],
                base_asset=cfg["base_asset"],
                quote_asset=cfg["quote_asset"],
                instrument_type="PERPETUAL",
                is_supported=not bool(row.get("in_delisting")),
                snapshot_date=snapshot_date,
                raw_payload=row,
            )
        )
    return out


def normalize_gate_candles(
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
    interval: str,
) -> list[NormalizedOHLCV]:
    out: list[NormalizedOHLCV] = []
    for row in rows:
        # Gate format: [t, volume, close, high, low, open, amount, ...]
        out.append(
            NormalizedOHLCV(
                exchange="gate",
                market_type="spot",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                frequency=interval,
                timestamp_utc=_s_to_dt(row[0]),
                open=_to_float(row[5]),
                high=_to_float(row[3]),
                low=_to_float(row[4]),
                close=_to_float(row[2]),
                volume=_to_float(row[1]),
                source_endpoint="candlesticks",
            )
        )
    return out


def normalize_gate_futures_candles(
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
    interval: str,
) -> list[NormalizedOHLCV]:
    out: list[NormalizedOHLCV] = []
    for row in rows:
        out.append(
            NormalizedOHLCV(
                exchange="gate",
                market_type="futures",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                frequency=interval,
                timestamp_utc=_s_to_dt(row.get("t")),
                open=_to_float(row.get("o")),
                high=_to_float(row.get("h")),
                low=_to_float(row.get("l")),
                close=_to_float(row.get("c")),
                volume=_to_float(row.get("v")),
                source_endpoint="futures_candlesticks",
            )
        )
    return out


def normalize_gate_funding(
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    funding_times_ms = [int(row.get("t") or 0) * 1000 for row in rows]
    interval_hours = _infer_funding_interval_hours_from_ms(
        funding_times_ms, default_hours=8
    )
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="gate",
                market_type="futures",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_s_to_dt(row.get("t")),
                funding_rate=_to_float(row.get("r")),
                open_interest=None,
                long_short_ratio=None,
                index_price=None,
                mark_price=None,
                source_endpoint="futures_funding_rate",
                funding_rate_type="periodic_fraction",
                funding_rate_interval_hours=interval_hours,
            )
        )
    return out


def normalize_gate_contract_stats(
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="gate",
                market_type="futures",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_s_to_dt(row.get("time")),
                funding_rate=None,
                open_interest=_to_float(
                    row.get("open_interest_usd") or row.get("open_interest")
                ),
                long_short_ratio=_to_float(
                    row.get("lsr_account") or row.get("lsr_taker")
                ),
                index_price=None,
                mark_price=_to_float(row.get("mark_price")),
                source_endpoint="futures_contract_stats",
            )
        )
    return out


def normalize_gate_index_price_candles(
    symbol: str,
    rows: list[dict[str, Any]],
    unified_symbol: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange="gate",
                market_type="futures",
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_s_to_dt(row.get("t")),
                funding_rate=None,
                open_interest=None,
                long_short_ratio=None,
                index_price=_to_float(row.get("c")),
                mark_price=None,
                source_endpoint="futures_index_candlesticks",
            )
        )
    return out


def normalize_iso_index_price(
    exchange: str,
    market_type: str,
    symbol: str,
    rows: list[list[Any]],
    unified_symbol: str,
    interval: str,
    endpoint: str,
) -> list[NormalizedPerpMetric]:
    out: list[NormalizedPerpMetric] = []
    for row in rows:
        out.append(
            NormalizedPerpMetric(
                exchange=exchange,
                market_type=market_type,
                symbol_native=symbol,
                symbol_unified=unified_symbol,
                timestamp_utc=_ms_to_dt(row[0]),
                funding_rate=None,
                open_interest=None,
                long_short_ratio=None,
                index_price=_to_float(row[4]),
                mark_price=None,
                source_endpoint=endpoint,
            )
        )
    return out
