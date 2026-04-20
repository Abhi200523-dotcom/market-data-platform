"""Dashboard application entrypoint."""
import logging
import sys
from pathlib import Path

import streamlit as st
import plotly.express as px

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from serving.queries import get_price_trend, get_sentiment_trend, get_combined_metrics
from config import TRACKED_SYMBOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

def main() -> None:
    st.set_page_config(page_title="Market Data Platform Dashboard", layout="wide")
    st.title("Market Data Platform Dashboard")

    symbol = st.selectbox("Choose a ticker", TRACKED_SYMBOLS)

    try:
        price_df = get_price_trend(symbol)
        sentiment_df = get_sentiment_trend(symbol)
        combined_df = get_combined_metrics(symbol)
    except Exception as exc:
        logging.exception("Dashboard query loading failed: %s", exc)
        st.error("Failed to load dashboard data.")
        st.code(str(exc))
        st.info("Make sure `market_data.duckdb` exists and the pipeline has loaded the gold tables.")
        return

    st.subheader("Price Trend")
    if not price_df.empty:
        fig1 = px.line(price_df, x="ts_utc", y="close_price", title=f"{symbol} Price")
        st.plotly_chart(fig1, use_container_width=True)
    else:
        st.info("No price data available for the selected symbol.")

    st.subheader("Sentiment Trend")
    if not sentiment_df.empty:
        fig2 = px.line(sentiment_df, x="published_utc", y="avg_sentiment", title=f"{symbol} Sentiment")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No sentiment data available for the selected symbol.")

    st.subheader("Combined Metrics")
    if not combined_df.empty:
        st.dataframe(combined_df)
    else:
        st.info("No combined metrics available for the selected symbol.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logging.exception("Dashboard failed: %s", exc)
        raise
