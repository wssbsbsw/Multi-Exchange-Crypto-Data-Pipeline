# Milestone 1 Runbook

This runbook is the single reference for setup, execution, verification, and reset.

## Scope (what this project does now)

Current implementation is Milestone 1 only.

- Collects market data from Binance, OKX, Coinbase, and Gate.
- Coinbase and Gate are ingested independently (not fallback-coupled).
- Writes raw API payloads to local files.
- Normalizes and loads to PostgreSQL staging tables.

Execution model:

- Batch jobs only (`snapshot_*` commands).
- No always-on polling daemon.

## Quick Start (Makefile)

After initial setup is done (`.venv` created, dependencies installed, `.env` configured with `POSTGRES_DSN`), you can run the pipeline with Make targets:

```bash
make reset-state && make snapshot-all
```

Other useful shortcuts:

- `make snapshot-exchange`
- `make snapshot-klines`
- `make snapshot-perp`
- `make test`

## Endpoints included

- Binance
  - Exchange Information (spot, USD-M, COIN-M)
  - Kline Candlestick Data (spot, USD-M, COIN-M)
  - Index Price Kline Data (USD-M, COIN-M)
  - Funding Rate History (USD-M, COIN-M)
  - Open Interest Statistics (USD-M, COIN-M)
  - Long/Short Ratio (USD-M, COIN-M)
- OKX
  - Instruments
  - Market Candles (`history-candles`)
  - Index Candlesticks History
  - Funding Rate History
  - Mark Price Candles
  - Open Interest Volume
  - Long/Short Account Ratio
- Coinbase
  - Products
  - Candles
- Gate
  - Products
  - Candlesticks

## Prerequisites

- Python 3.12+ (`python3`)
- Local PostgreSQL instance running on `localhost:5432`
- `psql` available in shell PATH

## Setup

### 1) Python environment

```bash
cd "/path/to/QF5214_Project-main"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2) PostgreSQL user/database

Create the pipeline user/database if missing:

```bash
DB_USER="qf5214"
DB_PASSWORD="<your_password>"
DB_NAME="multi_exchange"

psql postgres -tAc "SELECT 1 FROM pg_roles WHERE rolname='${DB_USER}'" | grep -q 1 || \
psql postgres -c "CREATE ROLE ${DB_USER} WITH LOGIN PASSWORD '${DB_PASSWORD}';"

psql postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" | grep -q 1 || \
psql postgres -c "CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};"
```

Connectivity check:

```bash
psql "postgresql://<db_user>:<db_password>@localhost:5432/<db_name>" \
  -c "SELECT current_database(), current_user;"
```

### 3) Environment config

```bash
cp .env.example .env
```

Set DSN in `.env`:

```env
POSTGRES_DSN=postgresql://<db_user>:<db_password>@localhost:5432/<db_name>
```

## Run the pipeline

### Run all stages

```bash
source .venv/bin/activate
python3 -m jobs.snapshot_all --as-of $(date -u +%F) --backfill-days 1
```

### Run stage-by-stage

```bash
python3 -m jobs.snapshot_exchange_info --as-of $(date -u +%F) --backfill-days 1
python3 -m jobs.snapshot_klines --as-of $(date -u +%F) --backfill-days 1
python3 -m jobs.snapshot_perp_metrics --as-of $(date -u +%F) --backfill-days 1
```

### Useful kline filters

```bash
python3 -m jobs.snapshot_klines --exchange binance --interval 1m --as-of $(date -u +%F) --backfill-days 1
python3 -m jobs.snapshot_klines --exchange okx --interval 1h --as-of $(date -u +%F) --backfill-days 1
python3 -m jobs.snapshot_klines --exchange coinbase --interval 1h --as-of $(date -u +%F) --backfill-days 1
python3 -m jobs.snapshot_klines --exchange gate --interval 1h --as-of $(date -u +%F) --backfill-days 1
```

## Outputs

Raw files:

- `data/raw/<exchange>/<endpoint>/dt=YYYY-MM-DD/run=<run_id>/*.json`

Staging tables:

- `raw_ingestion_log`
- `stg_instruments`
- `stg_ohlcv`
- `stg_perp_metrics`
  - Perp markets only (`binance` futures and `okx` swap)
  - Includes funding metadata: `funding_rate_type`, `funding_rate_interval_hours`

## Verify it works

### 1) Confirm batch completed

Look for logs of all stages:

- `snapshot_exchange_info summary`
- `snapshot_klines summary`
- `snapshot_perp_metrics summary`
- `snapshot_all summary`

### 2) Check row counts

```bash
psql "$POSTGRES_DSN" -c "SELECT COUNT(*) FROM raw_ingestion_log;"
psql "$POSTGRES_DSN" -c "SELECT COUNT(*) FROM stg_instruments;"
psql "$POSTGRES_DSN" -c "SELECT COUNT(*) FROM stg_ohlcv;"
psql "$POSTGRES_DSN" -c "SELECT COUNT(*) FROM stg_perp_metrics;"
```

### 3) Check endpoint coverage for a run

Replace `<RUN_ID>` with output run id:

```bash
psql "$POSTGRES_DSN" -c "\
SELECT exchange, endpoint, COUNT(*) \
FROM raw_ingestion_log \
WHERE run_id = '<RUN_ID>' \
GROUP BY exchange, endpoint \
ORDER BY exchange, endpoint;"
```

Expected endpoint families:

- Binance: `exchange_info`, `kline`, `index_price_kline`, `funding_rate_history`, `open_interest_statistics`, `long_short_ratio`
- OKX: `instruments`, `history_candles`, `history_index_candles`, `funding_rate_history`, `history_mark_price_candles`, `open_interest_volume`, `long_short_account_ratio`
- Coinbase: `products`, `candles`
- Gate: `products`, `candlesticks`

### 4) Inspect raw files directly

```bash
find data/raw -type f | head -n 20
```

### 5) Verify funding rate type/interval labeling

```bash
psql "$POSTGRES_DSN" -c "\
SELECT exchange, market_type, funding_rate_type, funding_rate_interval_hours, COUNT(*) \
FROM stg_perp_metrics \
WHERE funding_rate IS NOT NULL \
GROUP BY exchange, market_type, funding_rate_type, funding_rate_interval_hours \
ORDER BY exchange, market_type, funding_rate_type, funding_rate_interval_hours;"
```

### 6) Clean old synthetic spot-perp rows (only needed once if they already exist)

```bash
psql "$POSTGRES_DSN" -c "\
DELETE FROM stg_perp_metrics \
WHERE source_endpoint = 'unsupported_perp';"
```

## Tests

```bash
source .venv/bin/activate
python3 -m pytest -q
```

Optional integration test:

```bash
TEST_POSTGRES_DSN="$POSTGRES_DSN" \
python3 -m pytest -q tests/test_postgres_integration.py
```

## Reset to scratch state

Use Make target only:

```bash
make reset-state
```

What it does:

- Drops Milestone 1 staging/log tables from PostgreSQL.
- Deletes local raw payload files under `data/raw`.
- Recreates empty `data/raw` directory.

## Scope boundary

Not in runnable path yet:

- Dimension/fact marts
- BI/analytics views
- Full snowflake/star production layer

## Troubleshooting

### Postgres connection errors

```bash
psql "$POSTGRES_DSN" -c "SELECT 1;"
```

### Permission denied on tables

If tables were created by a different DB owner previously, grant ownership/privileges or recreate DB cleanly under `qf5214`.

### Exchange API transient errors

Re-run failed stage and inspect `raw_ingestion_log` for endpoint-level failures.
