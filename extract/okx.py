from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from clients.okx import OkxClient
from extract.common import iter_windows
from extract.types import RawPayloadEnvelope
from normalize.mappers import (
    normalize_iso_index_price,
    normalize_okx_funding,
    normalize_okx_instruments,
    normalize_okx_long_short,
    normalize_okx_mark_price,
    normalize_okx_market_candles,
    normalize_okx_open_interest,
    symbol_map,
)
from normalize.schemas import NormalizedInstrument, NormalizedOHLCV, NormalizedPerpMetric

LOGGER = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _collect_before_paged_rows(
    fetch_page: Callable[[str | None], dict[str, Any]],
    start_ms: int,
    end_ms: int,
    ts_getter: Callable[[Any], int],
    limit: int = 100,
    max_pages: int = 500,
) -> tuple[list[Any], list[dict[str, Any]]]:
    before: str | None = None
    seen_ts: set[int] = set()
    filtered_rows: list[Any] = []
    payloads: list[dict[str, Any]] = []
    page_count = 0
    prev_oldest_ts: int | None = None

    while page_count < max_pages:
        page_count += 1
        payload = fetch_page(before)
        payloads.append(payload)
        rows = payload.get("data", [])
        if not rows:
            break

        valid_ts: list[int] = []
        for row in rows:
            ts = ts_getter(row)
            if ts <= 0:
                continue
            valid_ts.append(ts)
            if ts in seen_ts:
                continue
            seen_ts.add(ts)
            if start_ms <= ts <= end_ms:
                filtered_rows.append(row)

        if not valid_ts:
            break

        oldest_ts = min(valid_ts)
        if prev_oldest_ts is not None and oldest_ts >= prev_oldest_ts:
            LOGGER.warning(
                "OKX pagination cursor not moving; breaking to avoid loop oldest_ts=%s prev_oldest_ts=%s",
                oldest_ts,
                prev_oldest_ts,
            )
            break
        prev_oldest_ts = oldest_ts

        if oldest_ts <= start_ms or len(rows) < limit:
            break
        before = str(oldest_ts - 1)

    if page_count >= max_pages:
        LOGGER.warning("Reached max_pages=%s for paged OKX fetch; truncating collection", max_pages)

    return filtered_rows, payloads


def _collect_windowed_rows(
    fetch_window: Callable[[int, int], dict[str, Any]],
    start_ms: int,
    end_ms: int,
    ts_getter: Callable[[Any], int],
    step_hours: int = 96,
) -> tuple[list[Any], list[dict[str, Any]]]:
    start_dt = datetime.fromtimestamp(start_ms / 1000, tz=timezone.utc)
    end_dt = datetime.fromtimestamp(end_ms / 1000, tz=timezone.utc)

    seen_ts: set[int] = set()
    filtered_rows: list[Any] = []
    payloads: list[dict[str, Any]] = []

    for window in iter_windows(start_dt, end_dt, step=timedelta(hours=step_hours)):
        payload = fetch_window(window.start_ms, window.end_ms)
        payloads.append(payload)
        for row in payload.get("data", []):
            ts = ts_getter(row)
            if ts <= 0 or ts in seen_ts:
                continue
            seen_ts.add(ts)
            if start_ms <= ts <= end_ms:
                filtered_rows.append(row)

    return filtered_rows, payloads


def fetch_instruments(
    client: OkxClient,
    config: dict[str, Any],
    snapshot_date,
) -> tuple[list[NormalizedInstrument], list[RawPayloadEnvelope]]:
    raw: list[RawPayloadEnvelope] = []
    records: list[NormalizedInstrument] = []

    inst_map = {"spot": "SPOT", "swap": "SWAP"}
    for market_type, inst_type in inst_map.items():
        payload = client.instruments(inst_type=inst_type)
        raw.append(
            RawPayloadEnvelope(
                exchange="okx",
                endpoint="instruments",
                market_type=market_type,
                symbol=None,
                fetched_at=_utcnow(),
                payload=payload,
            )
        )
        records.extend(
            normalize_okx_instruments(
                market_type=market_type,
                payload=payload,
                config_map=symbol_map(config, "okx", market_type),
                snapshot_date=snapshot_date,
            )
        )

    return records, raw


def fetch_index_candles(
    client: OkxClient,
    config: dict[str, Any],
    start_ms: int,
    end_ms: int,
    intervals: tuple[str, ...] = ("1m", "1h"),
) -> tuple[list[NormalizedOHLCV], list[NormalizedPerpMetric], list[RawPayloadEnvelope]]:
    raw: list[RawPayloadEnvelope] = []
    ohlcv_records: list[NormalizedOHLCV] = []
    perp_metric_records: list[NormalizedPerpMetric] = []

    bar_map = {"1m": "1m", "1h": "1H"}
    for cfg in config.get("okx", {}).get("swap", []):
        symbol = cfg["symbol"]
        index_symbol = cfg.get("index_symbol")
        unified_symbol = cfg["unified_symbol"]

        for interval in intervals:
            LOGGER.info(
                "OKX collecting market/index candles symbol=%s interval=%s window=[%s,%s]",
                symbol,
                interval,
                start_ms,
                end_ms,
            )
            bar = bar_map[interval]

            market_rows, market_payloads = _collect_before_paged_rows(
                fetch_page=lambda before: client.history_candles(
                    inst_id=symbol,
                    bar=bar,
                    before=before,
                    limit=100,
                ),
                start_ms=start_ms,
                end_ms=end_ms,
                ts_getter=lambda row: int(row[0]),
                limit=100,
            )
            for payload in market_payloads:
                raw.append(
                    RawPayloadEnvelope(
                        exchange="okx",
                        endpoint="history_candles",
                        market_type="swap",
                        symbol=symbol,
                        fetched_at=_utcnow(),
                        payload=payload,
                    )
                )
            ohlcv_records.extend(
                normalize_okx_market_candles(
                    symbol=symbol,
                    rows=market_rows,
                    unified_symbol=unified_symbol,
                    interval=interval,
                )
            )

            index_rows, index_payloads = _collect_before_paged_rows(
                fetch_page=lambda before: client.history_index_candles(
                    inst_id=index_symbol,
                    bar=bar,
                    before=before,
                    limit=100,
                ),
                start_ms=start_ms,
                end_ms=end_ms,
                ts_getter=lambda row: int(row[0]),
                limit=100,
            )
            for payload in index_payloads:
                raw.append(
                    RawPayloadEnvelope(
                        exchange="okx",
                        endpoint="history_index_candles",
                        market_type="swap",
                        symbol=symbol,
                        fetched_at=_utcnow(),
                        payload=payload,
                    )
                )

            perp_metric_records.extend(
                normalize_iso_index_price(
                    exchange="okx",
                    market_type="swap",
                    symbol=symbol,
                    rows=index_rows,
                    unified_symbol=unified_symbol,
                    interval=interval,
                    endpoint="history_index_candles",
                )
            )
            LOGGER.info(
                "OKX done market/index candles symbol=%s interval=%s market_rows=%s index_rows=%s",
                symbol,
                interval,
                len(market_rows),
                len(index_rows),
            )

    return ohlcv_records, perp_metric_records, raw


def fetch_funding_rate_history(
    client: OkxClient,
    config: dict[str, Any],
    start_ms: int,
    end_ms: int,
) -> tuple[list[NormalizedPerpMetric], list[RawPayloadEnvelope]]:
    raw: list[RawPayloadEnvelope] = []
    records: list[NormalizedPerpMetric] = []

    for cfg in config.get("okx", {}).get("swap", []):
        symbol = cfg["symbol"]
        unified_symbol = cfg["unified_symbol"]
        base_asset = cfg["base_asset"]
        LOGGER.info(
            "OKX collecting perp metrics symbol=%s base_asset=%s window=[%s,%s]",
            symbol,
            base_asset,
            start_ms,
            end_ms,
        )

        funding_rows, funding_payloads = _collect_before_paged_rows(
            fetch_page=lambda before: client.funding_rate_history(
                inst_id=symbol,
                before=before,
                limit=100,
            ),
            start_ms=start_ms,
            end_ms=end_ms,
            ts_getter=lambda row: int(row.get("fundingTime") or row.get("ts") or 0),
            limit=100,
        )
        for payload in funding_payloads:
            raw.append(
                RawPayloadEnvelope(
                    exchange="okx",
                    endpoint="funding_rate_history",
                    market_type="swap",
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=payload,
                )
            )
        records.extend(
            normalize_okx_funding(
                symbol=symbol,
                rows=funding_rows,
                unified_symbol=unified_symbol,
            )
        )

        mark_rows, mark_payloads = _collect_before_paged_rows(
            fetch_page=lambda before: client.history_mark_price_candles(
                inst_id=symbol,
                bar="1H",
                before=before,
                limit=100,
            ),
            start_ms=start_ms,
            end_ms=end_ms,
            ts_getter=lambda row: int(row[0]),
            limit=100,
        )
        for payload in mark_payloads:
            raw.append(
                RawPayloadEnvelope(
                    exchange="okx",
                    endpoint="history_mark_price_candles",
                    market_type="swap",
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=payload,
                )
            )
        records.extend(
            normalize_okx_mark_price(
                symbol=symbol,
                rows=mark_rows,
                unified_symbol=unified_symbol,
            )
        )

        oi_rows, oi_payloads = _collect_windowed_rows(
            fetch_window=lambda begin_ms, end_window_ms: client.open_interest_volume(
                ccy=base_asset,
                period="1H",
                begin_ms=begin_ms,
                end_ms=end_window_ms,
                limit=100,
            ),
            start_ms=start_ms,
            end_ms=end_ms,
            ts_getter=lambda row: int(row[0]),
            step_hours=96,
        )
        for payload in oi_payloads:
            raw.append(
                RawPayloadEnvelope(
                    exchange="okx",
                    endpoint="open_interest_volume",
                    market_type="swap",
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=payload,
                )
            )
        records.extend(
            normalize_okx_open_interest(
                symbol=symbol,
                rows=oi_rows,
                unified_symbol=unified_symbol,
            )
        )

        ls_rows, ls_payloads = _collect_windowed_rows(
            fetch_window=lambda begin_ms, end_window_ms: client.long_short_account_ratio(
                ccy=base_asset,
                period="1H",
                begin_ms=begin_ms,
                end_ms=end_window_ms,
                limit=100,
            ),
            start_ms=start_ms,
            end_ms=end_ms,
            ts_getter=lambda row: int(row[0]),
            step_hours=96,
        )
        for payload in ls_payloads:
            raw.append(
                RawPayloadEnvelope(
                    exchange="okx",
                    endpoint="long_short_account_ratio",
                    market_type="swap",
                    symbol=symbol,
                    fetched_at=_utcnow(),
                    payload=payload,
                )
            )
        records.extend(
            normalize_okx_long_short(
                symbol=symbol,
                rows=ls_rows,
                unified_symbol=unified_symbol,
            )
        )
        LOGGER.info(
            "OKX done perp metrics symbol=%s funding_rows=%s mark_rows=%s oi_rows=%s long_short_rows=%s",
            symbol,
            len(funding_rows),
            len(mark_rows),
            len(oi_rows),
            len(ls_rows),
        )

    return records, raw
