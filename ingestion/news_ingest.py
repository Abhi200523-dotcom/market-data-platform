"""News ingestion entrypoint."""
import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import logging

import pandas as pd
import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import NEWS_API_KEY
from config import DEFAULT_SYMBOL


def fetch_news_data(symbol: str = DEFAULT_SYMBOL, days_back: int = 3) -> pd.DataFrame:
    if not NEWS_API_KEY:
        raise ValueError("NEWS_API_KEY is not set in the environment.")

    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days_back)

    url = "https://finnhub.io/api/v1/company-news"
    params = {
        "symbol": symbol,
        "from": start_date.isoformat(),
        "to": end_date.isoformat(),
        "token": NEWS_API_KEY,
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    if not isinstance(data, list):
        raise ValueError(f"Unexpected API response: {data}")

    df = pd.DataFrame(data)
    if df.empty:
        # Keep a consistent schema even if no articles are returned.
        df = pd.DataFrame(
            columns=[
                "category",
                "datetime",
                "headline",
                "id",
                "image",
                "related",
                "source",
                "summary",
                "url",
            ]
        )

    if "datetime" in df.columns:
        df["published_at"] = pd.to_datetime(df["datetime"], unit="s", utc=True, errors="coerce")

    df["symbol"] = symbol
    df["ingestion_time"] = datetime.now(timezone.utc).isoformat()
    df["source"] = "finnhub"

    return df


def save_to_bronze(df: pd.DataFrame, symbol: str = DEFAULT_SYMBOL) -> str:
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    folder = os.path.join("storage", "bronze", "news", f"date={today}", f"symbol={symbol}")
    os.makedirs(folder, exist_ok=True)

    filename = os.path.join(folder, f"news_{now.strftime('%H%M%S')}.parquet")
    df.to_parquet(filename, index=False)
    logging.info(f"Saved {len(df)} rows to {filename}")
    return filename


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch company news and save it to bronze storage.")
    parser.add_argument("symbol", nargs="?", default=DEFAULT_SYMBOL, help="Ticker symbol to ingest.")
    parser.add_argument(
        "--days-back",
        type=int,
        default=3,
        help="Number of days of news to request, counting back from today.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        symbol = args.symbol.upper()
        df = fetch_news_data(symbol=symbol, days_back=args.days_back)
        save_to_bronze(df, symbol)
    except Exception as exc:
        logging.exception("News ingestion failed: %s", exc)
        raise
