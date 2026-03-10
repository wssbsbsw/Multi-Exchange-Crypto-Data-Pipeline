from __future__ import annotations

import argparse
from pprint import pprint

from jobs.runtime import add_common_args, build_context
from jobs.workflows import run_snapshot_klines


def main() -> None:
    parser = argparse.ArgumentParser(description="Snapshot OHLCV and index klines")
    add_common_args(parser)
    parser.add_argument(
        "--exchange",
        choices=["all", "binance", "okx", "coinbase", "gate"],
        default="all",
        help="Filter collection to one exchange family",
    )
    parser.add_argument(
        "--interval",
        choices=["1m", "1h"],
        default=None,
        help="Optional single interval override",
    )
    args = parser.parse_args()

    intervals = (args.interval,) if args.interval else ("1m", "1h")
    ctx = build_context(as_of=args.as_of, backfill_days=args.backfill_days)
    summary = run_snapshot_klines(ctx, exchange_filter=args.exchange, intervals=intervals)
    pprint(summary)


if __name__ == "__main__":
    main()
