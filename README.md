# Market Data Platform

An end-to-end market data pipeline that ingests raw price and news data, transforms it through bronze/silver/gold layers, loads curated outputs into DuckDB, and serves the results in a Streamlit dashboard.

This project was built to demonstrate practical data engineering patterns in a compact Python codebase:
- API ingestion
- bronze / silver / gold data modeling
- reproducible transforms
- data quality checks
- failure handling
- local analytics serving with DuckDB
- a lightweight dashboard layer

The project is currently configured to run for a single tracked symbol:
- `AAPL`

## Features

- Ingests intraday stock price data and company news from external APIs
- Stores raw API payloads in Parquet-based bronze storage
- Builds cleaned silver datasets for prices and news
- Creates gold-layer price, sentiment, and combined metrics
- Runs data quality checks before downstream feature generation
- Loads curated outputs into DuckDB for local analytics
- Exposes the final data through a Streamlit dashboard
- Includes storage inspection and reset utilities for reruns

## Architecture

```text
Price API / News API
        |
        v
   ingestion/
        |
        v
 storage/bronze/
        |
        v
  transforms/silver_*
        |
        v
 storage/silver/
        |
        v
   quality/checks.py
        |
        v
  transforms/gold_*
        |
        v
 storage/gold/
        |
        v
 serving/load_to_duckdb.py
        |
        v
   market_data.duckdb
        |
        v
  dashboard/app.py
```

## Project Structure

```text
market-data-platform/
|-- ingestion/
|-- transforms/
|-- storage/
|   |-- bronze/
|   |-- silver/
|   `-- gold/
|-- serving/
|-- dashboard/
|-- quality/
|-- orchestration/
|-- config.py
|-- requirements.txt
`-- README.md
```

## Tech Stack

- Python
- Pandas
- PyArrow
- Requests
- DuckDB
- Streamlit
- Plotly
- VADER Sentiment

## Data Flow

### 1. Ingestion

- [prices_ingest.py](ingestion/prices_ingest.py)
  Pulls intraday price data and writes raw Parquet files to bronze storage.
- [news_ingest.py](ingestion/news_ingest.py)
  Pulls company news and writes raw Parquet files to bronze storage.

### 2. Silver Transforms

- [silver_prices.py](transforms/silver_prices.py)
  Cleans price data, standardizes timestamps, and removes duplicates.
- [silver_news.py](transforms/silver_news.py)
  Cleans news data, standardizes timestamps, deduplicates rows, and adds sentiment scoring.

### 3. Quality Checks

- [checks.py](quality/checks.py)
  Validates core expectations on silver-layer data before downstream gold jobs run.

### 4. Gold Features

- [gold_price_features.py](transforms/gold_price_features.py)
  Builds price-derived metrics like short returns and rolling statistics.
- [gold_sentiment_features.py](transforms/gold_sentiment_features.py)
  Aggregates article sentiment into 5-minute feature buckets.
- [gold_combined_metrics.py](transforms/gold_combined_metrics.py)
  Joins price and sentiment features into a combined gold dataset.

### 5. Serving and Dashboard

- [load_to_duckdb.py](serving/load_to_duckdb.py)
  Loads gold outputs into a local DuckDB database.
- [queries.py](serving/queries.py)
  Provides query helpers used by the dashboard.
- [app.py](dashboard/app.py)
  Streamlit dashboard for visualizing the data.

## Data Sources

- Price data: Twelve Data
- News data: Finnhub

## Setup

### 1. Clone the repo

```bash
git clone <your-repo-url>
cd market-data-platform
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv stock-env
.\stock-env\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python -m venv stock-env
source stock-env/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add environment variables

Create a `.env` file in the project root with:

```env
PRICE_API_KEY=your_price_api_key
NEWS_API_KEY=your_news_api_key
```

## Configuration

The tracked symbol is configured in [config.py](config.py).

Current defaults:

```python
TRACKED_SYMBOLS = ["AAPL"]
DEFAULT_SYMBOL = TRACKED_SYMBOLS[0]
```

If you want to switch to another stock later, this is the first place to change.

## How To Run

### Run the full pipeline

```powershell
.\stock-env\Scripts\python.exe orchestration\run_pipeline.py
```

This runs:
1. price ingestion
2. news ingestion
3. silver transforms
4. quality checks
5. gold feature generation
6. DuckDB loading

The pipeline stops immediately if an important step fails.

### Run individual jobs

Price ingestion:

```powershell
.\stock-env\Scripts\python.exe ingestion\prices_ingest.py
```

News ingestion:

```powershell
.\stock-env\Scripts\python.exe ingestion\news_ingest.py
```

Silver prices:

```powershell
.\stock-env\Scripts\python.exe transforms\silver_prices.py
```

Silver news:

```powershell
.\stock-env\Scripts\python.exe transforms\silver_news.py
```

Gold price features:

```powershell
.\stock-env\Scripts\python.exe transforms\gold_price_features.py --as-of-date 2026-04-20
```

Gold sentiment features:

```powershell
.\stock-env\Scripts\python.exe transforms\gold_sentiment_features.py --as-of-date 2026-04-20
```

Gold combined metrics:

```powershell
.\stock-env\Scripts\python.exe transforms\gold_combined_metrics.py --as-of-date 2026-04-20
```

## Launch the Dashboard

After the pipeline has run and DuckDB has been loaded:

```powershell
streamlit run dashboard/app.py
```

The dashboard currently supports the configured tracked symbols from [config.py](config.py), which is presently `AAPL`.

## Storage Utilities

### Inspect storage contents

Use [storage_inventory.py](orchestration/storage_inventory.py) to see what files currently exist under `storage/`.

Summary only:

```powershell
.\stock-env\Scripts\python.exe orchestration\storage_inventory.py --summary-only
```

Detailed listing:

```powershell
.\stock-env\Scripts\python.exe orchestration\storage_inventory.py
```

### Reset generated storage files

Use [reset_storage.py](orchestration/reset_storage.py) to safely remove generated Parquet outputs before rerunning the pipeline.

Dry run:

```powershell
.\stock-env\Scripts\python.exe orchestration\reset_storage.py
```

Actually delete generated files:

```powershell
.\stock-env\Scripts\python.exe orchestration\reset_storage.py --confirm
```

Only reset selected layers:

```powershell
.\stock-env\Scripts\python.exe orchestration\reset_storage.py --targets silver gold --confirm
```

## Failure Handling

This project is designed to fail clearly rather than continue with bad upstream data.

- individual scripts use logging and raise exceptions when critical steps fail
- the pipeline runner checks step exit codes
- downstream stages stop if upstream stages break
- quality checks run before gold-layer loading

This helps prevent silently producing misleading outputs.

## Known Limitations

- The pipeline is currently configured for a single tracked symbol.
- The dashboard assumes DuckDB tables have already been loaded.
- Sentiment scoring currently uses VADER as a lightweight baseline rather than a domain-specific financial NLP model.
- The full orchestration flow is local-only and not yet containerized or scheduled in a production orchestrator.

## Possible Next Improvements

- support multiple tracked symbols in orchestration
- parameterize the full pipeline with a single `--as-of-date`
- add tests for transforms and checks
- add CI for linting and validation
- improve dashboard styling and filtering
- containerize the project with Docker

## Author

Built by Abhis as a practical market data engineering project for GitHub and LinkedIn portfolio sharing.
