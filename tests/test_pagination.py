from datetime import datetime, timedelta, timezone

from extract.common import INTERVAL_TO_SECONDS, interval_to_millis, iter_windows


def test_interval_to_millis_known_values():
    assert interval_to_millis("1m") == 60_000
    assert interval_to_millis("1h") == 3_600_000


def test_iter_windows_splits_range_without_overlap():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    end = datetime(2026, 1, 2, tzinfo=timezone.utc)
    windows = list(iter_windows(start, end, step=timedelta(hours=6)))

    assert len(windows) == 4
    assert windows[0].start == start
    assert windows[-1].end == end
    for idx in range(len(windows) - 1):
        assert windows[idx].end == windows[idx + 1].start


def test_backfill_window_count_for_coinbase_chunks():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    end = datetime(2026, 1, 31, tzinfo=timezone.utc)
    granularity = 60
    step = timedelta(seconds=granularity * 300)
    windows = list(iter_windows(start, end, step=step))

    expected = int((end - start).total_seconds() / (granularity * 300))
    assert len(windows) == expected
    assert "1m" in INTERVAL_TO_SECONDS
