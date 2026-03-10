from __future__ import annotations

import logging

from extract.binance import (
    fetch_exchange_information as fetch_binance_exchange_info,
)
from extract.binance import (
    fetch_klines_and_index_price,
    fetch_perp_metrics as fetch_binance_perp,
)
from extract.coinbase import (
    fetch_derivatives_instruments as fetch_coinbase_derivatives_instruments,
)
from extract.coinbase import (
    fetch_funding_rate_history as fetch_coinbase_funding,
)
from extract.coinbase import (
    fetch_products as fetch_coinbase_products,
)
from extract.coinbase import fetch_spot_data as fetch_coinbase_spot_data
from extract.gate import (
    fetch_futures_contracts as fetch_gate_futures_contracts,
)
from extract.gate import (
    fetch_futures_data as fetch_gate_futures_data,
)
from extract.gate import (
    fetch_futures_perp_metrics as fetch_gate_futures_perp_metrics,
)
from extract.gate import (
    fetch_products as fetch_gate_products,
)
from extract.gate import fetch_spot_data as fetch_gate_spot_data
from extract.okx import (
    fetch_funding_rate_history as fetch_okx_funding,
)
from extract.okx import fetch_index_candles as fetch_okx_index_candles
from extract.okx import fetch_instruments as fetch_okx_instruments
from load.raw_store import persist_raw_payloads

LOGGER = logging.getLogger(__name__)


def run_snapshot_exchange_info(ctx):
    LOGGER.info("snapshot_exchange_info start run_id=%s", ctx.run_id)
    ctx.loader.init_schema()

    instruments = []
    raw = []

    binance_inst, binance_raw = fetch_binance_exchange_info(
        client=ctx.clients.binance,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    instruments.extend(binance_inst)
    raw.extend(binance_raw)

    okx_inst, okx_raw = fetch_okx_instruments(
        client=ctx.clients.okx,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    instruments.extend(okx_inst)
    raw.extend(okx_raw)

    coinbase_inst, coinbase_raw = fetch_coinbase_products(
        client=ctx.clients.coinbase,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    instruments.extend(coinbase_inst)
    raw.extend(coinbase_raw)

    coinbase_deriv_inst, coinbase_deriv_raw = fetch_coinbase_derivatives_instruments(
        client=ctx.clients.coinbase,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    instruments.extend(coinbase_deriv_inst)
    raw.extend(coinbase_deriv_raw)

    gate_inst, gate_raw = fetch_gate_products(
        client=ctx.clients.gate,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    instruments.extend(gate_inst)
    raw.extend(gate_raw)

    gate_futures_inst, gate_futures_raw = fetch_gate_futures_contracts(
        client=ctx.clients.gate,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    instruments.extend(gate_futures_inst)
    raw.extend(gate_futures_raw)

    raw_logs = persist_raw_payloads(
        envelopes=raw,
        base_dir=ctx.settings.raw_base_dir,
        snapshot_date=ctx.as_of,
        run_id=ctx.run_id,
    )

    ctx.loader.upsert_stg_instruments(instruments)
    ctx.loader.upsert_raw_ingestion_log(raw_logs)

    summary = {
        "run_id": ctx.run_id,
        "spot_exchanges": ["coinbase", "gate"],
        "instrument_rows": len(instruments),
        "raw_files": len(raw_logs),
    }
    LOGGER.info("snapshot_exchange_info summary=%s", summary)
    return summary


def run_snapshot_klines(
    ctx, exchange_filter: str = "all", intervals: tuple[str, ...] = ("1m", "1h")
):
    LOGGER.info(
        "snapshot_klines start run_id=%s exchange_filter=%s intervals=%s window=[%s,%s]",
        ctx.run_id,
        exchange_filter,
        intervals,
        ctx.start_dt.isoformat(),
        ctx.end_dt.isoformat(),
    )
    ctx.loader.init_schema()

    ohlcv = []
    perp = []
    instruments = []
    raw = []

    if exchange_filter in {"all", "binance"}:
        LOGGER.info("snapshot_klines collecting exchange=binance")
        b_ohlcv, b_perp, b_raw = fetch_klines_and_index_price(
            client=ctx.clients.binance,
            config=ctx.instruments,
            start_ms=ctx.start_ms,
            end_ms=ctx.end_ms,
            intervals=intervals,
        )
        ohlcv.extend(b_ohlcv)
        perp.extend(b_perp)
        raw.extend(b_raw)

    if exchange_filter in {"all", "okx"}:
        LOGGER.info("snapshot_klines collecting exchange=okx")
        okx_ohlcv, okx_perp, okx_raw = fetch_okx_index_candles(
            client=ctx.clients.okx,
            config=ctx.instruments,
            start_ms=ctx.start_ms,
            end_ms=ctx.end_ms,
            intervals=intervals,
        )
        ohlcv.extend(okx_ohlcv)
        perp.extend(okx_perp)
        raw.extend(okx_raw)

    if exchange_filter in {"all", "coinbase"}:
        LOGGER.info("snapshot_klines collecting exchange=coinbase")
        c_inst, c_ohlcv, c_perp, c_raw = fetch_coinbase_spot_data(
            client=ctx.clients.coinbase,
            config=ctx.instruments,
            start=ctx.start_dt,
            end=ctx.end_dt,
            intervals=intervals,
        )
        instruments.extend(c_inst)
        ohlcv.extend(c_ohlcv)
        perp.extend(c_perp)
        raw.extend(c_raw)

    if exchange_filter in {"all", "gate"}:
        LOGGER.info("snapshot_klines collecting exchange=gate")
        g_inst, g_ohlcv, g_perp, g_raw = fetch_gate_spot_data(
            client=ctx.clients.gate,
            config=ctx.instruments,
            start=ctx.start_dt,
            end=ctx.end_dt,
            intervals=intervals,
        )
        instruments.extend(g_inst)
        ohlcv.extend(g_ohlcv)
        perp.extend(g_perp)
        raw.extend(g_raw)

        g_f_inst, g_f_ohlcv, g_f_perp, g_f_raw = fetch_gate_futures_data(
            client=ctx.clients.gate,
            config=ctx.instruments,
            start=ctx.start_dt,
            end=ctx.end_dt,
            intervals=intervals,
        )
        instruments.extend(g_f_inst)
        ohlcv.extend(g_f_ohlcv)
        perp.extend(g_f_perp)
        raw.extend(g_f_raw)

    raw_logs = persist_raw_payloads(
        envelopes=raw,
        base_dir=ctx.settings.raw_base_dir,
        snapshot_date=ctx.as_of,
        run_id=ctx.run_id,
    )

    if instruments:
        ctx.loader.upsert_stg_instruments(instruments)
    ctx.loader.upsert_stg_ohlcv(ohlcv)
    ctx.loader.upsert_stg_perp_metrics(perp)
    ctx.loader.upsert_raw_ingestion_log(raw_logs)

    summary = {
        "run_id": ctx.run_id,
        "ohlcv_rows": len(ohlcv),
        "perp_rows": len(perp),
        "raw_files": len(raw_logs),
    }
    LOGGER.info("snapshot_klines summary=%s", summary)
    return summary


def run_snapshot_perp_metrics(ctx):
    LOGGER.info(
        "snapshot_perp_metrics start run_id=%s window=[%s,%s]",
        ctx.run_id,
        ctx.start_dt.isoformat(),
        ctx.end_dt.isoformat(),
    )
    ctx.loader.init_schema()

    perp = []
    instruments = []
    raw = []

    b_perp, b_raw = fetch_binance_perp(
        client=ctx.clients.binance,
        config=ctx.instruments,
        start_ms=ctx.start_ms,
        end_ms=ctx.end_ms,
    )
    perp.extend(b_perp)
    raw.extend(b_raw)

    okx_perp, okx_raw = fetch_okx_funding(
        client=ctx.clients.okx,
        config=ctx.instruments,
        start_ms=ctx.start_ms,
        end_ms=ctx.end_ms,
    )
    perp.extend(okx_perp)
    raw.extend(okx_raw)

    coinbase_inst, coinbase_raw = fetch_coinbase_products(
        client=ctx.clients.coinbase,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    coinbase_deriv_inst, coinbase_deriv_raw = fetch_coinbase_derivatives_instruments(
        client=ctx.clients.coinbase,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    coinbase_perp, coinbase_perp_raw = fetch_coinbase_funding(
        client=ctx.clients.coinbase,
        config=ctx.instruments,
        start=ctx.start_dt,
        end=ctx.end_dt,
    )
    gate_inst, gate_raw = fetch_gate_products(
        client=ctx.clients.gate,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    gate_futures_inst, gate_futures_raw = fetch_gate_futures_contracts(
        client=ctx.clients.gate,
        config=ctx.instruments,
        snapshot_date=ctx.as_of,
    )
    gate_futures_perp, gate_futures_perp_raw = fetch_gate_futures_perp_metrics(
        client=ctx.clients.gate,
        config=ctx.instruments,
        start=ctx.start_dt,
        end=ctx.end_dt,
    )
    instruments.extend(coinbase_inst)
    instruments.extend(coinbase_deriv_inst)
    instruments.extend(gate_inst)
    instruments.extend(gate_futures_inst)
    perp.extend(coinbase_perp)
    perp.extend(gate_futures_perp)
    raw.extend(coinbase_raw)
    raw.extend(coinbase_deriv_raw)
    raw.extend(coinbase_perp_raw)
    raw.extend(gate_raw)
    raw.extend(gate_futures_raw)
    raw.extend(gate_futures_perp_raw)

    raw_logs = persist_raw_payloads(
        envelopes=raw,
        base_dir=ctx.settings.raw_base_dir,
        snapshot_date=ctx.as_of,
        run_id=ctx.run_id,
    )

    ctx.loader.upsert_stg_instruments(instruments)
    ctx.loader.upsert_stg_perp_metrics(perp)
    ctx.loader.upsert_raw_ingestion_log(raw_logs)

    summary = {
        "run_id": ctx.run_id,
        "spot_exchanges": ["coinbase", "gate"],
        "perp_rows": len(perp),
        "raw_files": len(raw_logs),
    }
    LOGGER.info("snapshot_perp_metrics summary=%s", summary)
    return summary


def run_snapshot_all(ctx):
    LOGGER.info("snapshot_all start run_id=%s", ctx.run_id)
    summary_exchange = run_snapshot_exchange_info(ctx)
    summary_klines = run_snapshot_klines(ctx)
    summary_perp = run_snapshot_perp_metrics(ctx)

    summary = {
        "run_id": ctx.run_id,
        "exchange_info": summary_exchange,
        "klines": summary_klines,
        "perp": summary_perp,
    }
    LOGGER.info("snapshot_all summary=%s", summary)
    return summary
