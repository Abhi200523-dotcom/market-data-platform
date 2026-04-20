"""Pipeline orchestration entrypoint."""
import logging
import subprocess
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

STEPS = [
    "ingestion/prices_ingest.py",
    "ingestion/news_ingest.py",
    "transforms/silver_prices.py",
    "transforms/silver_news.py",
    "quality/checks.py",
    "transforms/gold_price_features.py",
    "transforms/gold_sentiment_features.py",
    "transforms/gold_combined_metrics.py",
    "serving/load_to_duckdb.py",
]

for step in STEPS:
    logging.info("Running %s", step)
    result = subprocess.run([sys.executable, step])

    if result.returncode != 0:
        logging.error("Pipeline failed at %s with exit code %s", step, result.returncode)
        sys.exit(1)

logging.info("Pipeline completed successfully")
