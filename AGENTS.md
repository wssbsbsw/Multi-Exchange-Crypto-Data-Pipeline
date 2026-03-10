# AGENTS.md - Coding Agent Guidelines

This document provides guidelines for AI coding agents working in this cryptocurrency data engineering pipeline.

## Project Overview

Multi-exchange data pipeline for fetching, storing, and transforming cryptocurrency market data from exchanges (Binance, OKX, Coinbase, Gate.io). Built with Python 3.12, using batch processing jobs for ETL operations.

**Python Version:** 3.12.x (see `.python-version`)

## Build & Installation Commands

```bash
# Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser (required for web scraping)
playwright install chromium
```

## Test Commands

```bash
# Run all unit tests (quick)
pytest -q

# Run tests with verbose output
pytest -v

# Run a single test file
pytest tests/test_normalizers.py -v

# Run a specific test function
pytest tests/test_normalizers.py::test_normalize_binance_klines_maps_fields -v

# Run integration tests (requires PostgreSQL)
TEST_POSTGRES_DSN="$POSTGRES_DSN" pytest -m integration -v

# Run with coverage
pytest --cov=. --cov-report=term-missing
```

## Linting & Type Checking

No explicit linter configuration found. Recommended:

```bash
# If you add ruff or flake8 later:
# ruff check .
# mypy .
```

## Execution Commands

```bash
# Run full daily snapshot
python3 -m jobs.snapshot_all --as-of 2026-03-07 --backfill-days 30

# Run specific stages
python3 -m jobs.snapshot_exchange_info --as-of 2026-03-07 --backfill-days 30
python3 -m jobs.snapshot_klines --as-of 2026-03-07 --backfill-days 30
python3 -m jobs.snapshot_perp_metrics --as-of 2026-03-07 --backfill-days 30

# Filter by exchange and interval
python3 -m jobs.snapshot_klines --exchange binance --interval 1m --as-of 2026-03-07

# Run main pipeline orchestrator
python main.py

# Reset database state
make reset-state
```

## Code Style Guidelines

### Imports

Order imports in three groups, separated by blank lines:
1. Standard library imports
2. Third-party imports
3. Local imports

```python
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import yaml

from clients.http import HttpClient
from settings import get_settings
```

**Always** include `from __future__ import annotations` at the top for modern type hints.

### Type Hints

Use Python 3.10+ style type hints with lowercase generics:

```python
# CORRECT
def process(items: list[dict[str, Any]]) -> str | None:
    ...

# INCORRECT (old style)
def process(items: List[Dict[str, Any]]) -> Optional[str]:
    ...
```

Use `Any` sparingly. Prefer specific types when possible.

### Naming Conventions

- **Modules:** `snake_case.py` (e.g., `binance_api.py`, `http.py`)
- **Classes:** `PascalCase` (e.g., `BinanceClient`, `NormalizedOHLCV`)
- **Functions/Methods:** `snake_case` (e.g., `fetch_binance_klines`, `get_json`)
- **Constants:** `UPPER_SNAKE_CASE` (e.g., `LOGGER`, `POSTGRES_DSN`)
- **Private methods:** `_leading_underscore` (e.g., `_market_client`)

### Data Structures

Use `@dataclass(frozen=True)` for immutable data containers:

```python
@dataclass(frozen=True)
class NormalizedInstrument:
    exchange: str
    market_type: str
    symbol_native: str
    snapshot_date: date
    raw_payload: dict[str, Any]

    def to_record(self) -> dict[str, Any]:
        out = asdict(self)
        out["snapshot_date"] = self.snapshot_date.isoformat()
        return out
```

### Error Handling

- Raise `ValueError` for invalid arguments
- Use descriptive error messages with context
- Log errors before raising HTTP errors

```python
if market_type not in mapping:
    raise ValueError(f"Unsupported Binance market_type: {market_type}")

# HTTP errors
LOGGER.error(
    "HTTP error url=%s status=%s body=%s",
    url,
    response.status_code,
    response.text[:500],
)
response.raise_for_status()
```

### Logging

Use Python's `logging` module, not `print()`:

```python
import logging

LOGGER = logging.getLogger(__name__)

# In library/ETL code
LOGGER.info("Fetching klines for %s", symbol)
LOGGER.error("Failed to connect: %s", error)

# Print is acceptable in CLI entry points and notebooks
```

### Configuration

Use `python-dotenv` and `settings.py` pattern:

```python
@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    if load_dotenv is not None:
        load_dotenv()
    
    return AppSettings(
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        postgres_dsn=os.getenv("POSTGRES_DSN", "default_value"),
    )
```

Never hardcode credentials. Always use environment variables or `.env` file.

### Testing

- Use `pytest` framework
- Mark integration tests with `@pytest.mark.integration`
- Use `pytest.skip()` for missing dependencies
- Test files: `tests/test_<module>.py`
- Test functions: `test_<descriptive_name>()`

```python
@pytest.mark.integration
def test_postgres_upsert_idempotency():
    dsn = os.getenv("TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("TEST_POSTGRES_DSN is not set")
    
    # Test implementation
    assert result == expected
```

### Functions

- Include docstrings for public functions
- Keep functions focused on a single responsibility
- Prefer pure functions over side effects

```python
def fetch_binance_klines(
    symbols: list[str],
    start_date: str,
    end_date: str,
    interval: str = "1d",
) -> pd.DataFrame:
    """Fetch klines via Binance HTTP API into a DataFrame."""
    ...
```

### Database Operations

- Use `psycopg` with context managers
- Implement idempotent upserts
- Initialize schema before operations

```python
with loader.connect() as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM table WHERE id = %s", (id,))
```

## Project Structure

```
.
├── clients/           # HTTP clients for exchanges
├── config/            # YAML configuration files
├── data/              # Local data storage (raw/processed)
├── database/          # Database utilities
├── docs/              # Documentation
├── extract/           # Data extraction logic
├── ingestion/         # API ingestion and cloud utils
├── jobs/              # CLI entry points for batch jobs
├── load/              # Database loading logic
├── normalize/         # Data normalization and schemas
├── notebooks/         # Jupyter notebooks for analysis
├── scrapers/          # Web scraping utilities
├── tests/             # Unit and integration tests
├── transformations/   # Data transformation logic
├── main.py            # Pipeline orchestrator
├── settings.py        # Configuration management
├── pytest.ini         # Pytest configuration
└── requirements.txt   # Python dependencies
```

## Environment Variables

Required (see `.env.example`):
- `POSTGRES_DSN`: PostgreSQL connection string
- `LOG_LEVEL`: Logging level (default: INFO)
- `SNAPSHOT_AS_OF`: Date for snapshot (default: today)
- `BACKFILL_DAYS`: Number of days to backfill (default: 30)

## Common Tasks

### Adding a New Exchange Client

1. Create `clients/<exchange>.py` with a client class
2. Add normalizer functions in `normalize/mappers.py`
3. Add schema if needed in `normalize/schemas.py`
4. Create integration tests in `tests/`
5. Update `config/instruments.yml` with whitelist

### Adding a New Job

1. Create `jobs/snapshot_<name>.py` with argparse CLI
2. Use `add_common_args()` and `build_context()` from `runtime.py`
3. Implement workflow in `workflows.py`
4. Update `Makefile` with new target

## Important Notes

- **No always-on daemons**: All jobs are batch/cron-triggered
- **Idempotent operations**: Re-running jobs should not create duplicates
- **Raw data retention**: Keep original JSON in `data/raw/` partitioned by date
- **PostgreSQL staging**: Use upserts to handle re-runs
- **Async code**: Use `asyncio` module but avoid mixing with synchronous code unnecessarily
