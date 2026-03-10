from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True)
class NormalizedInstrument:
    exchange: str
    market_type: str
    symbol_native: str
    symbol_unified: str
    base_asset: str
    quote_asset: str
    instrument_type: str
    is_supported: bool
    snapshot_date: date
    raw_payload: dict[str, Any]

    def to_record(self) -> dict[str, Any]:
        out = asdict(self)
        out["snapshot_date"] = self.snapshot_date.isoformat()
        return out


@dataclass(frozen=True)
class NormalizedOHLCV:
    exchange: str
    market_type: str
    symbol_native: str
    symbol_unified: str
    frequency: str
    timestamp_utc: datetime
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    volume: float | None
    source_endpoint: str

    def to_record(self) -> dict[str, Any]:
        out = asdict(self)
        out["timestamp_utc"] = self.timestamp_utc.isoformat()
        return out


@dataclass(frozen=True)
class NormalizedPerpMetric:
    exchange: str
    market_type: str
    symbol_native: str
    symbol_unified: str
    timestamp_utc: datetime
    funding_rate: float | None
    open_interest: float | None
    long_short_ratio: float | None
    index_price: float | None
    mark_price: float | None
    source_endpoint: str
    funding_rate_type: str | None = None
    funding_rate_interval_hours: int | None = None

    def to_record(self) -> dict[str, Any]:
        out = asdict(self)
        out["timestamp_utc"] = self.timestamp_utc.isoformat()
        return out
