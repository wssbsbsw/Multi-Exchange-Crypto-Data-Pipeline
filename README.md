# Multi-Exchange DE Pipeline (Milestone 1)

This implementation covers Milestone 1 only:

- Binance endpoints (spot + USD-M + COIN-M as required)
- OKX endpoints (instruments, market/index candles, funding, mark price, open interest, long-short ratio)
- Coinbase spot metadata/candles
- Gate spot metadata/candles
- Raw JSON retention to local partitioned storage
- PostgreSQL staging loads with idempotent upserts
- Daily snapshot CLI jobs (`snapshot_exchange_info`, `snapshot_klines`, `snapshot_perp_metrics`, `snapshot_all`)

For full setup and execution details, use [`docs/runbook.md`](docs/runbook.md).

Execution model:

- Batch jobs only (manual/cron-triggered)
- No always-on polling daemon

## 1) Setup (from zero)

1. Create and activate virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:
An automated data engineering pipeline designed to fetch, store, and transform cryptocurrency market data from Binance and Gate.io.

## 🛠 Setup & Installation

1. **Python Environment**
* **Python Version**: `3.12.x` (Recommended)
* **Environment**: Ensure your virtual environment (`.venv`) is active.

```bash
pip install -r requirements.txt
```

3. Configure environment:

```bash
cp .env.example .env
```

4. Edit `.env` and set at minimum:

- `POSTGRES_DSN`
- Optional: base URLs, retry/backoff, snapshot defaults

## 2) Instrument whitelist config

Whitelist is in `config/instruments.yml`.

Current defaults:

- Binance spot: `BTCUSDT`, `ETHUSDT`, `SOLUSDT`
- Binance USD-M: `BTCUSDT`, `ETHUSDT`, `SOLUSDT`
- Binance COIN-M: `BTCUSD_PERP`, `ETHUSD_PERP`
- OKX spot: `BTC-USDT`, `ETH-USDT`, `SOL-USDT`
- OKX swap: `BTC-USDT-SWAP`, `ETH-USDT-SWAP`, `SOL-USDT-SWAP`
- Coinbase spot: `BTC-USD`, `ETH-USD`, `SOL-USD`
- Gate spot: `BTC_USDT`, `ETH_USDT`, `SOL_USDT`

## 3) Run jobs

Run a full daily snapshot:

```bash
python3 -m jobs.snapshot_all --as-of 2026-03-07 --backfill-days 30
```

Or run by stage:

```bash
python3 -m jobs.snapshot_exchange_info --as-of 2026-03-07 --backfill-days 30
python3 -m jobs.snapshot_klines --as-of 2026-03-07 --backfill-days 30
python3 -m jobs.snapshot_perp_metrics --as-of 2026-03-07 --backfill-days 30
```

Optional filter example:

```bash
python3 -m jobs.snapshot_klines --exchange binance --interval 1m --as-of 2026-03-07 --backfill-days 30
python3 -m jobs.snapshot_klines --exchange gate --interval 1h --as-of 2026-03-07 --backfill-days 30
```

## 4) Output locations

- Raw payload files:
  - `data/raw/<exchange>/<endpoint>/dt=YYYY-MM-DD/run=<run_id>/*.json`
- PostgreSQL staging tables:
  - `raw_ingestion_log`
  - `stg_instruments`
  - `stg_ohlcv`
  - `stg_perp_metrics`
    - Includes `funding_rate_type` and `funding_rate_interval_hours`
    - Contains only derivative markets (`binance usdm/coinm`, `okx swap`), not spot placeholders

## 5) Daily scheduling (cron)

Example: run daily at `02:30 UTC`.

```cron
30 2 * * * cd /path/to/QF5214_Project-main && /usr/bin/env bash -lc 'source .venv/bin/activate && python3 -m jobs.snapshot_all --as-of $(date -u +\%F) --backfill-days 1 >> logs/snapshot_all.log 2>&1'
```

Use `--backfill-days 30` for first historical load, then `--backfill-days 1` for daily incrementals.

## 6) Tests

Run unit tests:

```bash
pytest -q
```

Optional PostgreSQL integration test:

```bash
TEST_POSTGRES_DSN="$POSTGRES_DSN" pytest -q tests/test_postgres_integration.py
```

## 7) Reset from scratch

```bash
make reset-state
```
2. **Browser Automation**
This project uses Playwright for web scraping. After installing requirements, you must install the browser engines:
```bash
playwright install chromium
```

3. **Access to cloud**
1) If not already installed, do "pip install google-cloud-storage" on bash
2) Ensure your gmail has already been added as editor
3) Do "gcloud auth application-default login" on bash and login with the gmail provided to the cloud

## Running the Pipeline
To fetch fresh data and update all technical indicators with a single command, run:
```bash
python main.py
```

**What happens under the hood:**
- **Binance Ingestion**: Fetches BTC price data via the official API.
- **Gate.io Scraping**: Launches a headless browser to capture perpetual futures market data.
- **Data Transformation**: Automatically calculates 7-day Moving Averages and saves the results.

## Directory
1) cloudUtil: for all functions related to cloud (e.g. data storing, data retrieval)
2) webscrapingUtil: for all functions related to webscraping

## 📂 Directory Structure

```text
crypto_pipeline/
├── data/
│   ├── processed/
│   │   └── (Silver Layer: Data with calculated indicators)
│   └── raw/
│       └── (Bronze Layer: Original API and Scraped CSVs)
├── ingestion/
│   ├── binance_api.py  (Script for official API fetching)
│   └── cloudUtil.py    (Google Cloud storage utilities)
├── scrapers/
│   └── webscrapingUtil.py (Gate.io scraper logic)
├── transformations/
│   └── indicators.py   (Technical analysis & MA7 logic)
├── notebooks/
│   └── Data Notebook Demo.ipynb (Research & Visualization)
├── main.py             (The Master Switch / Orchestrator)
└── run_scrapers.py     (Driver script for web scraping)
```
