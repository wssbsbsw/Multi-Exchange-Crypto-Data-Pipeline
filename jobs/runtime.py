from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4

from clients.binance import BinanceClient
from clients.coinbase import CoinbaseClient, CoinbaseDerivativesAuth
from clients.gate import GateClient
from clients.http import HttpClient
from clients.okx import OkxClient
from load.db import PostgresLoader
from settings import AppSettings, get_instrument_config, get_settings


@dataclass(frozen=True)
class ClientRegistry:
    binance: BinanceClient
    okx: OkxClient
    coinbase: CoinbaseClient
    gate: GateClient


@dataclass(frozen=True)
class JobContext:
    run_id: str
    settings: AppSettings
    instruments: dict
    clients: ClientRegistry
    loader: PostgresLoader
    as_of: date
    backfill_days: int
    start_dt: datetime
    end_dt: datetime
    start_ms: int
    end_ms: int


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def compute_window(as_of: date, backfill_days: int) -> tuple[datetime, datetime]:
    start_date = as_of - timedelta(days=backfill_days)
    start_dt = datetime.combine(start_date, time.min).replace(tzinfo=timezone.utc)
    requested_end_dt = datetime.combine(as_of + timedelta(days=1), time.min).replace(
        tzinfo=timezone.utc
    ) - timedelta(milliseconds=1)
    now_dt = datetime.now(tz=timezone.utc)
    end_dt = min(requested_end_dt, now_dt)
    return start_dt, end_dt


def build_clients(settings: AppSettings) -> ClientRegistry:
    spot = HttpClient(
        base_url=settings.binance_spot_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
    )
    usdm = HttpClient(
        base_url=settings.binance_usdm_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
    )
    coinm = HttpClient(
        base_url=settings.binance_coinm_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
    )
    okx_http = HttpClient(
        base_url=settings.okx_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
    )
    coinbase_http = HttpClient(
        base_url=settings.coinbase_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
        default_headers={"User-Agent": "multi-exchange-pipeline/1.0"},
    )
    coinbase_derivatives_http = HttpClient(
        base_url=settings.coinbase_derivatives_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
        default_headers={"User-Agent": "multi-exchange-pipeline/1.0"},
    )
    gate_http = HttpClient(
        base_url=settings.gate_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.request_max_retries,
        backoff_seconds=settings.request_backoff_seconds,
    )
    coinbase_derivatives_auth = None
    if (
        settings.coinbase_derivatives_api_key
        and settings.coinbase_derivatives_passphrase
        and settings.coinbase_derivatives_secret
    ):
        coinbase_derivatives_auth = CoinbaseDerivativesAuth(
            api_key=settings.coinbase_derivatives_api_key,
            passphrase=settings.coinbase_derivatives_passphrase,
            secret=settings.coinbase_derivatives_secret,
        )
    return ClientRegistry(
        binance=BinanceClient(spot=spot, usdm=usdm, coinm=coinm),
        okx=OkxClient(okx_http),
        coinbase=CoinbaseClient(
            coinbase_http,
            derivatives_client=coinbase_derivatives_http,
            derivatives_auth=coinbase_derivatives_auth,
        ),
        gate=GateClient(gate_http),
    )


def build_context(
    as_of: date | None = None, backfill_days: int | None = None
) -> JobContext:
    settings = get_settings()
    configure_logging(settings.log_level)

    run_as_of = as_of or settings.snapshot_as_of
    run_backfill = (
        backfill_days if backfill_days is not None else settings.backfill_days
    )
    start_dt, end_dt = compute_window(run_as_of, run_backfill)

    instruments = get_instrument_config()
    clients = build_clients(settings)
    loader = PostgresLoader(settings.postgres_dsn)

    return JobContext(
        run_id=str(uuid4()),
        settings=settings,
        instruments=instruments,
        clients=clients,
        loader=loader,
        as_of=run_as_of,
        backfill_days=run_backfill,
        start_dt=start_dt,
        end_dt=end_dt,
        start_ms=int(start_dt.timestamp() * 1000),
        end_ms=int(end_dt.timestamp() * 1000),
    )


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--as-of", type=date.fromisoformat, default=None)
    parser.add_argument("--backfill-days", type=int, default=None)
