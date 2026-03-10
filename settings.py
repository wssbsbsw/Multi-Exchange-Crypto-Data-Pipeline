from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


@dataclass(frozen=True)
class AppSettings:
    log_level: str
    snapshot_as_of: date
    backfill_days: int
    request_timeout_seconds: int
    request_max_retries: int
    request_backoff_seconds: float
    postgres_dsn: str
    raw_base_dir: Path
    binance_spot_base_url: str
    binance_usdm_base_url: str
    binance_coinm_base_url: str
    okx_base_url: str
    coinbase_base_url: str
    coinbase_derivatives_base_url: str
    coinbase_derivatives_api_key: str | None
    coinbase_derivatives_passphrase: str | None
    coinbase_derivatives_secret: str | None
    gate_base_url: str


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    if load_dotenv is not None:
        load_dotenv()

    snapshot_default = datetime.now(tz=timezone.utc).date().isoformat()
    snapshot_as_of = date.fromisoformat(os.getenv("SNAPSHOT_AS_OF", snapshot_default))

    return AppSettings(
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        snapshot_as_of=snapshot_as_of,
        backfill_days=int(os.getenv("BACKFILL_DAYS", "30")),
        request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        request_max_retries=int(os.getenv("REQUEST_MAX_RETRIES", "4")),
        request_backoff_seconds=float(os.getenv("REQUEST_BACKOFF_SECONDS", "0.6")),
        postgres_dsn=os.getenv(
            "POSTGRES_DSN",
            "postgresql://postgres:postgres@localhost:5432/multi_exchange",
        ),
        raw_base_dir=Path(os.getenv("RAW_BASE_DIR", "data/raw")),
        binance_spot_base_url=os.getenv(
            "BINANCE_SPOT_BASE_URL", "https://api.binance.com"
        ),
        binance_usdm_base_url=os.getenv(
            "BINANCE_USDM_BASE_URL", "https://fapi.binance.com"
        ),
        binance_coinm_base_url=os.getenv(
            "BINANCE_COINM_BASE_URL", "https://dapi.binance.com"
        ),
        okx_base_url=os.getenv("OKX_BASE_URL", "https://www.okx.com"),
        coinbase_base_url=os.getenv(
            "COINBASE_BASE_URL", "https://api.exchange.coinbase.com"
        ),
        coinbase_derivatives_base_url=os.getenv(
            "COINBASE_DERIVATIVES_BASE_URL", "https://api.exchange.fairx.net"
        ),
        coinbase_derivatives_api_key=os.getenv("COINBASE_DERIVATIVES_API_KEY"),
        coinbase_derivatives_passphrase=os.getenv("COINBASE_DERIVATIVES_PASSPHRASE"),
        coinbase_derivatives_secret=os.getenv("COINBASE_DERIVATIVES_SECRET"),
        gate_base_url=os.getenv("GATE_BASE_URL", "https://api.gateio.ws"),
    )


@lru_cache(maxsize=1)
def get_instrument_config(path: str = "config/instruments.yml") -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("Instrument config must be a YAML mapping")
    return data
