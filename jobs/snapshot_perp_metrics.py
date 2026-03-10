from __future__ import annotations

import argparse
from pprint import pprint

from jobs.runtime import add_common_args, build_context
from jobs.workflows import run_snapshot_perp_metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Snapshot perp metrics")
    add_common_args(parser)
    args = parser.parse_args()

    ctx = build_context(as_of=args.as_of, backfill_days=args.backfill_days)
    summary = run_snapshot_perp_metrics(ctx)
    pprint(summary)


if __name__ == "__main__":
    main()
