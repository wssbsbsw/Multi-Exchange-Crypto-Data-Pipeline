.PHONY: snapshot-all snapshot-exchange snapshot-klines snapshot-perp test reset-state

snapshot-all:
	source .venv/bin/activate && python3 -m jobs.snapshot_all --as-of $$(date -u +%F) --backfill-days 1

snapshot-exchange:
	source .venv/bin/activate && python3 -m jobs.snapshot_exchange_info --as-of $$(date -u +%F) --backfill-days 1

snapshot-klines:
	source .venv/bin/activate && python3 -m jobs.snapshot_klines --as-of $$(date -u +%F) --backfill-days 1

snapshot-perp:
	source .venv/bin/activate && python3 -m jobs.snapshot_perp_metrics --as-of $$(date -u +%F) --backfill-days 1

test:
	source .venv/bin/activate && python3 -m pytest -q

reset-state:
	@if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	if [ -z "$$POSTGRES_DSN" ]; then \
		echo "POSTGRES_DSN is not set. Add it to .env first."; \
		exit 1; \
	fi; \
	echo "Resetting Milestone 1 tables in $$POSTGRES_DSN"; \
	psql "$$POSTGRES_DSN" -c "DROP TABLE IF EXISTS raw_ingestion_log CASCADE;"; \
	psql "$$POSTGRES_DSN" -c "DROP TABLE IF EXISTS stg_perp_metrics CASCADE;"; \
	psql "$$POSTGRES_DSN" -c "DROP TABLE IF EXISTS stg_ohlcv CASCADE;"; \
	psql "$$POSTGRES_DSN" -c "DROP TABLE IF EXISTS stg_instruments CASCADE;"; \
	echo "Clearing local raw payload files..."; \
	rm -rf data/raw; \
	mkdir -p data/raw; \
	echo "Reset complete."
