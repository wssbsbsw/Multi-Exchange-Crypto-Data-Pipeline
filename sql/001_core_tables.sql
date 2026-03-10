CREATE TABLE IF NOT EXISTS raw_ingestion_log (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL,
    exchange TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    market_type TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT '',
    file_path TEXT NOT NULL,
    status TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (run_id, exchange, endpoint, market_type, symbol, file_path)
);

CREATE TABLE IF NOT EXISTS stg_instruments (
    snapshot_date DATE NOT NULL,
    exchange TEXT NOT NULL,
    market_type TEXT NOT NULL,
    symbol_native TEXT NOT NULL,
    symbol_unified TEXT NOT NULL,
    base_asset TEXT NOT NULL,
    quote_asset TEXT NOT NULL,
    instrument_type TEXT NOT NULL,
    is_supported BOOLEAN NOT NULL,
    raw_payload JSONB NOT NULL,
    inserted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (snapshot_date, exchange, market_type, symbol_native)
);

CREATE TABLE IF NOT EXISTS stg_ohlcv (
    exchange TEXT NOT NULL,
    market_type TEXT NOT NULL,
    symbol_native TEXT NOT NULL,
    symbol_unified TEXT NOT NULL,
    frequency TEXT NOT NULL,
    timestamp_utc TIMESTAMPTZ NOT NULL,
    open DOUBLE PRECISION,
    high DOUBLE PRECISION,
    low DOUBLE PRECISION,
    close DOUBLE PRECISION,
    volume DOUBLE PRECISION,
    source_endpoint TEXT NOT NULL,
    inserted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (exchange, market_type, symbol_native, frequency, timestamp_utc)
);

CREATE TABLE IF NOT EXISTS stg_perp_metrics (
    exchange TEXT NOT NULL,
    market_type TEXT NOT NULL,
    symbol_native TEXT NOT NULL,
    symbol_unified TEXT NOT NULL,
    timestamp_utc TIMESTAMPTZ NOT NULL,
    funding_rate DOUBLE PRECISION,
    funding_rate_type TEXT,
    funding_rate_interval_hours INTEGER,
    open_interest DOUBLE PRECISION,
    long_short_ratio DOUBLE PRECISION,
    index_price DOUBLE PRECISION,
    mark_price DOUBLE PRECISION,
    source_endpoint TEXT NOT NULL,
    inserted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (exchange, market_type, symbol_native, timestamp_utc)
);

ALTER TABLE stg_perp_metrics
    ADD COLUMN IF NOT EXISTS funding_rate_type TEXT;

ALTER TABLE stg_perp_metrics
    ADD COLUMN IF NOT EXISTS funding_rate_interval_hours INTEGER;
