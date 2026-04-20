"""Price ingestion entrypoint."""
import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import PRICE_API_KEY
from config import DEFAULT_SYMBOL


def fetch_price_data(symbol: str = DEFAULT_SYMBOL) -> pd.DataFrame:
    if not PRICE_API_KEY:
        raise ValueError("PRICE_API_KEY is not set in the environment.")

    url = "https://api.twelvedata.com/time_series"
    params = {
        "symbol": symbol,
        "interval": "5min",
        "apikey": PRICE_API_KEY,
        "outputsize": 50,
        "format": "JSON",
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    if "values" not in data:
        raise ValueError(f"Unexpected API response: {data}")

    df = pd.DataFrame(data["values"])
    df["symbol"] = symbol
    df["ingestion_time"] = datetime.now(timezone.utc).isoformat()
    df["source"] = "twelvedata"

    for column in ["open", "high", "low", "close", "volume"]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    return df


def save_to_bronze(df: pd.DataFrame, symbol: str = DEFAULT_SYMBOL) -> str:
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    folder = os.path.join("storage", "bronze", "prices", f"date={today}", f"symbol={symbol}")
    os.makedirs(folder, exist_ok=True)

    filename = os.path.join(folder, f"prices_{now.strftime('%H%M%S')}.parquet")
    df.to_parquet(filename, index=False)
    logging.info(f"Saved {len(df)} rows to {filename}")
    return filename


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch price data and save it to bronze storage.")
    parser.add_argument("symbol", nargs="?", default=DEFAULT_SYMBOL, help="Ticker symbol to ingest.")
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        symbol = args.symbol.upper()
        df = fetch_price_data(symbol)
        save_to_bronze(df, symbol)
    except Exception as exc:
        logging.exception("Price ingestion failed: %s", exc)
        raise
