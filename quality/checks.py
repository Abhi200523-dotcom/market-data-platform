"""Data quality checks."""

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

def check_prices(df):
    assert df["ts_utc"].notna().all(), "Null timestamps found in prices"
    assert df["close_price"].notna().all(), "Null close prices found"
    assert (df["close_price"] >= 0).all(), "Negative prices found"
    assert not df.duplicated(subset=["symbol", "ts_utc"]).any(), "Duplicate price keys found"

def check_news(df):
    assert df["published_utc"].notna().all(), "Null published timestamps found in news"
    assert df["headline"].notna().all(), "Null headlines found"
    assert df["sentiment_score"].between(-1, 1).all(), "Invalid sentiment scores found"
    assert not df.duplicated(subset=["symbol", "headline", "published_utc"]).any(), "Duplicate news rows found"


def run_checks(as_of_date: str | None = None) -> None:
    partition_date = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prices_path = PROJECT_ROOT / "storage" / "silver" / "prices" / f"date={partition_date}" / "prices_silver.parquet"
    news_path = PROJECT_ROOT / "storage" / "silver" / "news" / f"date={partition_date}" / "news_silver.parquet"

    logging.info("Loading silver prices from %s", prices_path)
    prices = pd.read_parquet(prices_path)
    logging.info("Loading silver news from %s", news_path)
    news = pd.read_parquet(news_path)

    check_prices(prices)
    check_news(news)
    logging.info("All quality checks passed for partition %s", partition_date)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run silver-layer data quality checks.")
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="Optional partition date in YYYY-MM-DD format. Defaults to current UTC date.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        run_checks(as_of_date=args.as_of_date)
    except Exception as exc:
        logging.exception("Data quality checks failed: %s", exc)
        raise
