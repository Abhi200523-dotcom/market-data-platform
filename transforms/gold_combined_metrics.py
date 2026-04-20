"""Build combined gold-layer metrics."""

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

PRICE_REQUIRED_COLUMNS = {"symbol", "ts_utc", "close_price", "return_5m"}
SENTIMENT_REQUIRED_COLUMNS = {"symbol", "published_utc", "avg_sentiment", "headline_count"}


def validate_columns(df: pd.DataFrame, required_columns: set[str], dataset_name: str) -> None:
    missing = required_columns.difference(df.columns)
    if missing:
        raise ValueError(f"{dataset_name} is missing required columns: {sorted(missing)}")


def build_gold_combined_metrics(as_of_date: str | None = None) -> Path:
    partition_date = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    price_path = (
        PROJECT_ROOT / "storage" / "gold" / "price_features" / f"date={partition_date}" / "price_features_gold.parquet"
    )
    sentiment_path = (
        PROJECT_ROOT
        / "storage"
        / "gold"
        / "sentiment_features"
        / f"date={partition_date}"
        / "sentiment_features_gold.parquet"
    )

    logging.info("Loading gold price features from %s", price_path)
    price_df = pd.read_parquet(price_path)
    logging.info("Loaded %s gold price feature rows", len(price_df))

    logging.info("Loading gold sentiment features from %s", sentiment_path)
    sentiment_df = pd.read_parquet(sentiment_path)
    logging.info("Loaded %s gold sentiment feature rows", len(sentiment_df))

    validate_columns(price_df, PRICE_REQUIRED_COLUMNS, "Gold price features")
    validate_columns(sentiment_df, SENTIMENT_REQUIRED_COLUMNS, "Gold sentiment features")

    prices = price_df.copy()
    prices["ts_utc"] = pd.to_datetime(prices["ts_utc"], utc=True, errors="coerce")
    prices = prices.dropna(subset=["symbol", "ts_utc"]).sort_values(["symbol", "ts_utc"]).reset_index(drop=True)

    sentiment = sentiment_df.copy()
    sentiment["published_utc"] = pd.to_datetime(sentiment["published_utc"], utc=True, errors="coerce")
    sentiment["avg_sentiment"] = pd.to_numeric(sentiment["avg_sentiment"], errors="coerce")
    sentiment["headline_count"] = pd.to_numeric(sentiment["headline_count"], errors="coerce").fillna(0).astype(int)
    sentiment = sentiment.dropna(subset=["symbol", "published_utc"]).sort_values(["symbol", "published_utc"]).reset_index(drop=True)
    sentiment = sentiment.rename(columns={"published_utc": "ts_utc"})

    combined = prices.merge(
        sentiment[["symbol", "ts_utc", "avg_sentiment", "headline_count"]],
        on=["symbol", "ts_utc"],
        how="left",
    )

    combined["headline_count"] = combined["headline_count"].fillna(0).astype(int)
    combined["has_news_signal"] = combined["headline_count"].gt(0)
    combined["sentiment_weighted_return"] = combined["return_5m"] * combined["avg_sentiment"]
    combined["feature_date"] = combined["ts_utc"].dt.date

    logging.info(
        "Built %s combined metric rows across %s symbols",
        len(combined),
        combined["symbol"].nunique(),
    )

    output_folder = PROJECT_ROOT / "storage" / "gold" / "combined_metrics" / f"date={partition_date}"
    output_folder.mkdir(parents=True, exist_ok=True)

    output_path = output_folder / "combined_metrics_gold.parquet"
    combined.to_parquet(output_path, index=False)
    logging.info("Saved combined gold metrics to %s", output_path)
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the gold-layer combined metrics dataset.")
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="Optional partition date in YYYY-MM-DD format. Defaults to current UTC date.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_gold_combined_metrics(as_of_date=args.as_of_date)
    except Exception as exc:
        logging.exception("Gold combined metrics transform failed: %s", exc)
        raise
