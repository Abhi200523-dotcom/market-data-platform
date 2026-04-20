"""Transform raw bronze news data into a cleaned silver dataset."""

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

BRONZE_NEWS_GLOB = "storage/bronze/news/date=*/symbol=*/*.parquet"
REQUIRED_COLUMNS = {"headline", "symbol", "ingestion_time"}

analyzer = SentimentIntensityAnalyzer()


def score_text(text: str) -> tuple[float, str]:
    normalized_text = text or ""
    score = analyzer.polarity_scores(normalized_text)["compound"]

    if score >= 0.05:
        label = "positive"
    elif score <= -0.05:
        label = "negative"
    else:
        label = "neutral"

    return score, label


def load_bronze_news_files(pattern: str = BRONZE_NEWS_GLOB) -> pd.DataFrame:
    files = sorted(PROJECT_ROOT.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No bronze news files found for pattern: {pattern}")

    df_list = [pd.read_parquet(file) for file in files]
    df = pd.concat(df_list, ignore_index=True)
    logging.info("Loaded %s bronze news files with %s total rows", len(files), len(df))
    return df


def validate_columns(df: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"Bronze news data is missing required columns: {sorted(missing)}")


def clean_news(df: pd.DataFrame) -> pd.DataFrame:
    validate_columns(df)

    cleaned = df.copy()

    if "published_at" in cleaned.columns:
        cleaned["published_at"] = pd.to_datetime(cleaned["published_at"], utc=True, errors="coerce")
    elif "datetime" in cleaned.columns:
        cleaned["published_at"] = pd.to_datetime(cleaned["datetime"], unit="s", utc=True, errors="coerce")
    else:
        cleaned["published_at"] = pd.NaT

    cleaned["ingestion_time"] = pd.to_datetime(cleaned["ingestion_time"], utc=True, errors="coerce")

    for column in ["headline", "summary", "source", "url", "category", "related", "image"]:
        if column in cleaned.columns:
            cleaned[column] = cleaned[column].fillna("").astype(str).str.strip()

    if "id" in cleaned.columns:
        cleaned["id"] = pd.to_numeric(cleaned["id"], errors="coerce").astype("Int64")

    sentiment = cleaned["headline"].apply(score_text)
    cleaned["sentiment_score"] = sentiment.str[0]
    cleaned["sentiment_label"] = sentiment.str[1]

    cleaned = cleaned.rename(
        columns={
            "id": "article_id",
            "source": "source_name",
            "published_at": "published_utc",
        }
    )

    cleaned["article_date"] = cleaned["published_utc"].dt.date
    cleaned = cleaned.dropna(subset=["symbol", "headline", "published_utc"])
    cleaned = cleaned[cleaned["headline"].ne("")]

    if "article_id" in cleaned.columns and cleaned["article_id"].notna().any():
        dedupe_keys = ["symbol", "article_id"]
    else:
        dedupe_keys = ["symbol", "headline", "published_utc"]

    cleaned = cleaned.sort_values(
        ["symbol", "published_utc", "ingestion_time"],
        ascending=[True, True, True],
    )
    cleaned = cleaned.drop_duplicates(subset=dedupe_keys, keep="last")
    cleaned = cleaned.sort_values(
        ["symbol", "published_utc", "headline"],
        na_position="last",
    ).reset_index(drop=True)

    preferred_order = [
        "symbol",
        "article_id",
        "published_utc",
        "article_date",
        "headline",
        "summary",
        "source_name",
        "category",
        "url",
        "image",
        "related",
        "sentiment_score",
        "sentiment_label",
        "ingestion_time",
        "datetime",
    ]
    ordered_columns = [column for column in preferred_order if column in cleaned.columns]
    remaining_columns = [column for column in cleaned.columns if column not in ordered_columns]
    cleaned = cleaned[ordered_columns + remaining_columns]

    logging.info("Prepared %s silver news rows after cleaning", len(cleaned))
    return cleaned


def save_to_silver(df: pd.DataFrame, as_of_date: str | None = None) -> Path:
    partition_date = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder = PROJECT_ROOT / "storage" / "silver" / "news" / f"date={partition_date}"
    folder.mkdir(parents=True, exist_ok=True)

    output_path = folder / "news_silver.parquet"
    df.to_parquet(output_path, index=False)
    logging.info("Saved silver news to %s", output_path)
    return output_path


def build_silver_news(as_of_date: str | None = None) -> Path:
    bronze_df = load_bronze_news_files()
    silver_df = clean_news(bronze_df)
    return save_to_silver(silver_df, as_of_date=as_of_date)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the silver-layer news dataset.")
    parser.add_argument(
        "--as-of-date",
        default=None,
        help="Optional output partition date in YYYY-MM-DD format. Defaults to current UTC date.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        build_silver_news(as_of_date=args.as_of_date)
    except Exception as exc:
        logging.exception("Silver news transform failed: %s", exc)
        raise
