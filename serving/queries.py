"""Query helpers for the serving layer."""

import logging
from pathlib import Path

import duckdb
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "market_data.duckdb"


def run_query(query: str, params: list | None = None) -> pd.DataFrame:
    conn = None
    try:
        conn = duckdb.connect(str(DB_PATH), read_only=True)
        if params is None:
            return conn.execute(query).fetchdf()
        return conn.execute(query, params).fetchdf()
    except Exception as exc:
        logging.exception("DuckDB query failed: %s", exc)
        raise
    finally:
        if conn is not None:
            conn.close()


def get_price_trend(symbol: str) -> pd.DataFrame:
    query = """
        SELECT ts_utc, close_price, return_5m, rolling_avg_30m, rolling_volatility
        FROM price_features
        WHERE symbol = ?
        ORDER BY ts_utc
    """
    return run_query(query, [symbol])


def get_sentiment_trend(symbol: str) -> pd.DataFrame:
    query = """
        SELECT published_utc, avg_sentiment, headline_count
        FROM sentiment_features
        WHERE symbol = ?
        ORDER BY published_utc
    """
    return run_query(query, [symbol])


def get_combined_metrics(symbol: str) -> pd.DataFrame:
    query = """
        SELECT ts_utc, close_price, return_5m, avg_sentiment, headline_count, has_news_signal, sentiment_weighted_return
        FROM combined_metrics
        WHERE symbol = ?
        ORDER BY ts_utc
    """
    return run_query(query, [symbol])
