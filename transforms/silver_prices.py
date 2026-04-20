"""Transform raw bronze price data into a cleaned silver dataset."""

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

BRONZE_PRICES_GLOB = "storage/bronze/prices/date=*/symbol=*/*.parquet"
REQUIRED_COLUMNS = {"datetime", "symbol", "open", "high", "low", "close", "volume"}


def load_bronze_price_files(pattern: str = BRONZE_PRICES_GLOB) -> pd.DataFrame:
    files = sorted(PROJECT_ROOT.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No bronze price files found for pattern: {pattern}")

    df_list = [pd.read_parquet(file) for file in files]
    df = pd.concat(df_list, ignore_index=True)
    logging.info("Loaded %s bronze price files with %s total rows", len(files), len(df))
    return df


def validate_columns(df: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"Bronze price data is missing required columns: {sorted(missing)}")


def clean_prices(df: pd.DataFrame) -> pd.DataFrame:
    validate_columns(df)

    cleaned = df.copy()
    cleaned["datetime"] = pd.to_datetime(cleaned["datetime"], utc=True, errors="coerce")

    if "ingestion_time" in cleaned.columns:
        cleaned["ingestion_time"] = pd.to_datetime(cleaned["ingestion_time"], utc=True, errors="coerce")

    for column in ["open", "high", "low", "close", "volume"]:
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce")

    cleaned = cleaned.rename(
        columns={
            "datetime": "ts_utc",
            "open": "open_price",
            "high": "high_price",
            "low": "low_price",
            "close": "close_price",
        }
    )

    cleaned["trade_date"] = cleaned["ts_utc"].dt.date
    cleaned = cleaned.dropna(subset=["symbol", "ts_utc", "close_price"])

    sort_columns = ["symbol", "ts_utc"]
    ascending = [True, True]
    if "ingestion_time" in cleaned.columns:
        sort_columns.append("ingestion_time")
        ascending.append(True)

    cleaned = cleaned.sort_values(sort_columns, ascending=ascending)
    cleaned = cleaned.drop_duplicates(subset=["symbol", "ts_utc"], keep="last")
    cleaned = cleaned.sort_values(["symbol", "ts_utc"]).reset_index(drop=True)

    logging.info("Prepared %s silver price rows after cleaning", len(cleaned))
    return cleaned


def save_to_silver(df: pd.DataFrame, as_of_date: str | None = None) -> Path:
    partition_date = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder = PROJECT_ROOT / "storage" / "silver" / "prices" / f"date={partition_date}"
    folder.mkdir(parents=True, exist_ok=True)

    output_path = folder / "prices_silver.parquet"
    df.to_parquet(output_path, index=False)
    logging.info("Saved silver prices to %s", output_path)
    return output_path


def build_silver_prices(as_of_date: str | None = None) -> Path:
    bronze_df = load_bronze_price_files()
    silver_df = clean_prices(bronze_df)
    return save_to_silver(silver_df, as_of_date=as_of_date)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the silver-layer prices dataset.")
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="Optional output partition date in YYYY-MM-DD format. Defaults to current UTC date.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_silver_prices(as_of_date=args.as_of_date)
    except Exception as exc:
        logging.exception("Silver price transform failed: %s", exc)
        raise
