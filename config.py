"""Project configuration."""
import os
from dotenv import load_dotenv

load_dotenv()

PRICE_API_KEY = os.getenv("PRICE_API_KEY")
NEWS_API_KEY = os.getenv("NEWS_API_KEY")
TRACKED_SYMBOLS = ["AAPL"]
DEFAULT_SYMBOL = TRACKED_SYMBOLS[0]
