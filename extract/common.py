from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterator


INTERVAL_TO_SECONDS = {
    "1m": 60,
    "3m": 180,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "2h": 7200,
    "4h": 14400,
    "6h": 21600,
    "8h": 28800,
    "12h": 43200,
    "1d": 86400,
}


@dataclass(frozen=True)
class TimeWindow:
    start: datetime
    end: datetime

    @property
    def start_ms(self) -> int:
        return int(self.start.timestamp() * 1000)

    @property
    def end_ms(self) -> int:
        return int(self.end.timestamp() * 1000)

    @property
    def start_s(self) -> int:
        return int(self.start.timestamp())

    @property
    def end_s(self) -> int:
        return int(self.end.timestamp())


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def interval_to_millis(interval: str) -> int:
    if interval not in INTERVAL_TO_SECONDS:
        raise ValueError(f"Unsupported interval: {interval}")
    return INTERVAL_TO_SECONDS[interval] * 1000


def iter_windows(
    start: datetime,
    end: datetime,
    step: timedelta,
) -> Iterator[TimeWindow]:
    start = ensure_utc(start)
    end = ensure_utc(end)

    cursor = start
    while cursor < end:
        nxt = min(cursor + step, end)
        yield TimeWindow(start=cursor, end=nxt)
        cursor = nxt
