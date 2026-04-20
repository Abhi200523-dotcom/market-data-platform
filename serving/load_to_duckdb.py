"""Load curated datasets into DuckDB."""

import logging
import sys
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

def load_gold_to_duckdb():
    database_path = PROJECT_ROOT / "market_data.duckdb"
    logging.info("Loading gold datasets into DuckDB at %s", database_path)
    conn = duckdb.connect(str(database_path))

    conn.execute("""
        CREATE OR REPLACE TABLE combined_metrics AS
        SELECT * FROM read_parquet('storage/gold/combined_metrics/date=*/combined_metrics_gold.parquet')
    """)

    conn.execute("""
        CREATE OR REPLACE TABLE price_features AS
        SELECT * FROM read_parquet('storage/gold/price_features/date=*/price_features_gold.parquet')
    """)

    conn.execute("""
        CREATE OR REPLACE TABLE sentiment_features AS
        SELECT * FROM read_parquet('storage/gold/sentiment_features/date=*/sentiment_features_gold.parquet')
    """)

    logging.info("Loaded gold tables into DuckDB")
    conn.close()

if __name__ == "__main__":
    try:
        load_gold_to_duckdb()
    except Exception as exc:
        logging.exception("Loading gold data into DuckDB failed: %s", exc)
        raise
