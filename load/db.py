from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterable

import psycopg
from psycopg.types.json import Json

from normalize.schemas import NormalizedInstrument, NormalizedOHLCV, NormalizedPerpMetric


class PostgresLoader:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    @contextmanager
    def connect(self):
        with psycopg.connect(self.dsn) as conn:
            yield conn

    def run_sql_file(self, path: str | Path) -> None:
        sql = Path(path).read_text(encoding="utf-8")
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
            conn.commit()

    def init_schema(self) -> None:
        self.run_sql_file("sql/001_core_tables.sql")

    def upsert_raw_ingestion_log(self, rows: list[dict]) -> None:
        if not rows:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO raw_ingestion_log (
                        run_id, exchange, endpoint, market_type, symbol, file_path,
                        status, row_count, checksum_sha256, fetched_at
                    )
                    VALUES (
                        %(run_id)s, %(exchange)s, %(endpoint)s, %(market_type)s, %(symbol)s,
                        %(file_path)s, %(status)s, %(row_count)s, %(checksum_sha256)s,
                        %(fetched_at)s
                    )
                    ON CONFLICT (run_id, exchange, endpoint, market_type, symbol, file_path)
                    DO UPDATE SET
                        status = EXCLUDED.status,
                        row_count = EXCLUDED.row_count,
                        checksum_sha256 = EXCLUDED.checksum_sha256,
                        fetched_at = EXCLUDED.fetched_at
                    """,
                    rows,
                )
            conn.commit()

    def upsert_stg_instruments(self, records: Iterable[NormalizedInstrument]) -> None:
        rows = list(records)
        if not rows:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO stg_instruments (
                        snapshot_date, exchange, market_type, symbol_native, symbol_unified,
                        base_asset, quote_asset, instrument_type, is_supported, raw_payload
                    )
                    VALUES (
                        %(snapshot_date)s, %(exchange)s, %(market_type)s, %(symbol_native)s,
                        %(symbol_unified)s, %(base_asset)s, %(quote_asset)s,
                        %(instrument_type)s, %(is_supported)s, %(raw_payload)s
                    )
                    ON CONFLICT (snapshot_date, exchange, market_type, symbol_native)
                    DO UPDATE SET
                        symbol_unified = EXCLUDED.symbol_unified,
                        base_asset = EXCLUDED.base_asset,
                        quote_asset = EXCLUDED.quote_asset,
                        instrument_type = EXCLUDED.instrument_type,
                        is_supported = EXCLUDED.is_supported,
                        raw_payload = EXCLUDED.raw_payload,
                        inserted_at = NOW()
                    """,
                    [
                        {
                            "snapshot_date": r.snapshot_date,
                            "exchange": r.exchange,
                            "market_type": r.market_type,
                            "symbol_native": r.symbol_native,
                            "symbol_unified": r.symbol_unified,
                            "base_asset": r.base_asset,
                            "quote_asset": r.quote_asset,
                            "instrument_type": r.instrument_type,
                            "is_supported": r.is_supported,
                            "raw_payload": Json(r.raw_payload),
                        }
                        for r in rows
                    ],
                )
            conn.commit()

    def upsert_stg_ohlcv(self, records: Iterable[NormalizedOHLCV]) -> None:
        rows = list(records)
        if not rows:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO stg_ohlcv (
                        exchange, market_type, symbol_native, symbol_unified, frequency,
                        timestamp_utc, open, high, low, close, volume, source_endpoint
                    )
                    VALUES (
                        %(exchange)s, %(market_type)s, %(symbol_native)s, %(symbol_unified)s,
                        %(frequency)s, %(timestamp_utc)s, %(open)s, %(high)s, %(low)s,
                        %(close)s, %(volume)s, %(source_endpoint)s
                    )
                    ON CONFLICT (exchange, market_type, symbol_native, frequency, timestamp_utc)
                    DO UPDATE SET
                        symbol_unified = EXCLUDED.symbol_unified,
                        open = EXCLUDED.open,
                        high = EXCLUDED.high,
                        low = EXCLUDED.low,
                        close = EXCLUDED.close,
                        volume = EXCLUDED.volume,
                        source_endpoint = EXCLUDED.source_endpoint,
                        inserted_at = NOW()
                    """,
                    [
                        {
                            "exchange": r.exchange,
                            "market_type": r.market_type,
                            "symbol_native": r.symbol_native,
                            "symbol_unified": r.symbol_unified,
                            "frequency": r.frequency,
                            "timestamp_utc": r.timestamp_utc,
                            "open": r.open,
                            "high": r.high,
                            "low": r.low,
                            "close": r.close,
                            "volume": r.volume,
                            "source_endpoint": r.source_endpoint,
                        }
                        for r in rows
                    ],
                )
            conn.commit()

    def upsert_stg_perp_metrics(self, records: Iterable[NormalizedPerpMetric]) -> None:
        rows = list(records)
        if not rows:
            return
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO stg_perp_metrics (
                        exchange, market_type, symbol_native, symbol_unified, timestamp_utc,
                        funding_rate, funding_rate_type, funding_rate_interval_hours,
                        open_interest, long_short_ratio, index_price, mark_price,
                        source_endpoint
                    )
                    VALUES (
                        %(exchange)s, %(market_type)s, %(symbol_native)s, %(symbol_unified)s,
                        %(timestamp_utc)s, %(funding_rate)s, %(funding_rate_type)s,
                        %(funding_rate_interval_hours)s, %(open_interest)s,
                        %(long_short_ratio)s, %(index_price)s, %(mark_price)s,
                        %(source_endpoint)s
                    )
                    ON CONFLICT (exchange, market_type, symbol_native, timestamp_utc)
                    DO UPDATE SET
                        symbol_unified = EXCLUDED.symbol_unified,
                        funding_rate = COALESCE(EXCLUDED.funding_rate, stg_perp_metrics.funding_rate),
                        funding_rate_type = COALESCE(EXCLUDED.funding_rate_type, stg_perp_metrics.funding_rate_type),
                        funding_rate_interval_hours = COALESCE(EXCLUDED.funding_rate_interval_hours, stg_perp_metrics.funding_rate_interval_hours),
                        open_interest = COALESCE(EXCLUDED.open_interest, stg_perp_metrics.open_interest),
                        long_short_ratio = COALESCE(EXCLUDED.long_short_ratio, stg_perp_metrics.long_short_ratio),
                        index_price = COALESCE(EXCLUDED.index_price, stg_perp_metrics.index_price),
                        mark_price = COALESCE(EXCLUDED.mark_price, stg_perp_metrics.mark_price),
                        source_endpoint = EXCLUDED.source_endpoint,
                        inserted_at = NOW()
                    """,
                    [
                        {
                            "exchange": r.exchange,
                            "market_type": r.market_type,
                            "symbol_native": r.symbol_native,
                            "symbol_unified": r.symbol_unified,
                            "timestamp_utc": r.timestamp_utc,
                            "funding_rate": r.funding_rate,
                            "funding_rate_type": r.funding_rate_type,
                            "funding_rate_interval_hours": r.funding_rate_interval_hours,
                            "open_interest": r.open_interest,
                            "long_short_ratio": r.long_short_ratio,
                            "index_price": r.index_price,
                            "mark_price": r.mark_price,
                            "source_endpoint": r.source_endpoint,
                        }
                        for r in rows
                    ],
                )
            conn.commit()
