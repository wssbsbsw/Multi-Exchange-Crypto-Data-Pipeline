from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from extract.types import RawPayloadEnvelope


def _safe(value: str | None) -> str:
    if not value:
        return "all"
    return value.replace("/", "_")


def _payload_row_count(payload: Any) -> int:
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, list):
            return len(data)
        if isinstance(data, dict):
            return len(data)
        return len(payload)
    return 1


def persist_raw_payloads(
    envelopes: list[RawPayloadEnvelope],
    base_dir: Path,
    snapshot_date,
    run_id,
) -> list[dict[str, Any]]:
    logs: list[dict[str, Any]] = []
    date_part = snapshot_date.isoformat()

    for idx, envelope in enumerate(envelopes, start=1):
        rel_dir = Path(
            envelope.exchange,
            envelope.endpoint,
            f"dt={date_part}",
            f"run={run_id}",
        )
        full_dir = base_dir / rel_dir
        full_dir.mkdir(parents=True, exist_ok=True)

        symbol = _safe(envelope.symbol)
        file_name = (
            f"{envelope.market_type}_{symbol}_{envelope.fetched_at.strftime('%H%M%S')}_{idx:04d}.json"
        )
        file_path = full_dir / file_name

        payload_str = json.dumps(envelope.payload, ensure_ascii=True, sort_keys=True)
        file_path.write_text(payload_str, encoding="utf-8")

        checksum = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
        row_count = _payload_row_count(envelope.payload)

        logs.append(
            {
                "run_id": run_id,
                "exchange": envelope.exchange,
                "endpoint": envelope.endpoint,
                "market_type": envelope.market_type,
                "symbol": envelope.symbol or "",
                "file_path": str(file_path),
                "status": "SUCCESS",
                "row_count": row_count,
                "checksum_sha256": checksum,
                "fetched_at": envelope.fetched_at,
            }
        )

    return logs
