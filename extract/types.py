from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class RawPayloadEnvelope:
    exchange: str
    endpoint: str
    market_type: str
    symbol: str | None
    fetched_at: datetime
    payload: Any
