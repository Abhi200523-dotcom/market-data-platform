"""Build gold-layer sentiment aggregation features."""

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

REQUIRED_COLUMNS = {"symbol", "published_utc", "sentiment_score", "headline"}


def validate_columns(df: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"Silver news data is missing required columns: {sorted(missing)}")


def build_gold_sentiment_features(as_of_date: str | None = None) -> Path:
    partition_date = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    input_path = PROJECT_ROOT / "storage" / "silver" / "news" / f"date={partition_date}" / "news_silver.parquet"

    logging.info("Loading silver news from %s", input_path)
    df = pd.read_parquet(input_path)
    logging.info("Loaded %s silver news rows", len(df))

    validate_columns(df)

    working = df.copy()
    working["published_utc"] = pd.to_datetime(working["published_utc"], utc=True, errors="coerce")
    working["sentiment_score"] = pd.to_numeric(working["sentiment_score"], errors="coerce")
    working["headline"] = working["headline"].fillna("").astype(str).str.strip()

    working = working.dropna(subset=["symbol", "published_utc", "sentiment_score"])
    working = working[working["headline"].ne("")]
    working = working.sort_values(["symbol", "published_utc"]).reset_index(drop=True)

    agg = (
        working.set_index("published_utc")
        .groupby("symbol")
        .resample("5min")
        .agg(
            avg_sentiment=("sentiment_score", "mean"),
            headline_count=("headline", "count"),
        )
        .reset_index()
    )

    agg["feature_date"] = agg["published_utc"].dt.date
    logging.info("Calculated %s five-minute sentiment feature rows", len(agg))

    output_folder = PROJECT_ROOT / "storage" / "gold" / "sentiment_features" / f"date={partition_date}"
    output_folder.mkdir(parents=True, exist_ok=True)

    output_path = output_folder / "sentiment_features_gold.parquet"
    agg.to_parquet(output_path, index=False)
    logging.info("Saved gold sentiment features to %s", output_path)
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the gold-layer sentiment features dataset.")
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="Optional partition date in YYYY-MM-DD format. Defaults to current UTC date.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_gold_sentiment_features(as_of_date=args.as_of_date)
    except Exception as exc:
        logging.exception("Gold sentiment features transform failed: %s", exc)
        raise
