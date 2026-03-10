from datetime import datetime, timezone
from pathlib import Path

from extract.types import RawPayloadEnvelope
from load.raw_store import persist_raw_payloads


def test_persist_raw_payloads_writes_partitioned_files(tmp_path: Path):
    envelopes = [
        RawPayloadEnvelope(
            exchange="binance",
            endpoint="kline",
            market_type="spot",
            symbol="BTCUSDT",
            fetched_at=datetime(2026, 3, 7, 0, 0, tzinfo=timezone.utc),
            payload=[[1, 2, 3]],
        )
    ]

    logs = persist_raw_payloads(
        envelopes=envelopes,
        base_dir=tmp_path,
        snapshot_date=datetime(2026, 3, 7, tzinfo=timezone.utc).date(),
        run_id="test-run",
    )

    assert len(logs) == 1
    file_path = Path(logs[0]["file_path"])
    assert file_path.exists()
    assert "dt=2026-03-07" in str(file_path)
    assert logs[0]["row_count"] == 1
    assert len(logs[0]["checksum_sha256"]) == 64
