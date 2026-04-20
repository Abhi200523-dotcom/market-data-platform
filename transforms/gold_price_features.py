"""Build gold-layer price features."""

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


def build_gold_price_features(as_of_date: str | None = None) -> Path:
    partition_date = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    input_path = PROJECT_ROOT / "storage" / "silver" / "prices" / f"date={partition_date}" / "prices_silver.parquet"
    logging.info("Loading silver prices from %s", input_path)
    df = pd.read_parquet(input_path)
    logging.info("Loaded %s silver price rows", len(df))

    df = df.sort_values(["symbol", "ts_utc"])
    df["return_5m"] = df.groupby("symbol")["close_price"].pct_change()
    df["rolling_avg_30m"] = df.groupby("symbol")["close_price"].transform(lambda x: x.rolling(6).mean())
    df["rolling_volatility"] = df.groupby("symbol")["return_5m"].transform(lambda x: x.rolling(6).std())
    logging.info("Calculated gold price features for %s symbols", df["symbol"].nunique())

    folder = PROJECT_ROOT / "storage" / "gold" / "price_features" / f"date={partition_date}"
    folder.mkdir(parents=True, exist_ok=True)

    output_path = folder / "price_features_gold.parquet"
    df.to_parquet(output_path, index=False)
    logging.info("Saved gold price features to %s", output_path)
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the gold-layer price features dataset.")
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="Optional partition date in YYYY-MM-DD format. Defaults to current UTC date.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_gold_price_features(as_of_date=args.as_of_date)
    except Exception as exc:
        logging.exception("Gold price features transform failed: %s", exc)
        raise
