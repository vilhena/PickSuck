"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{PROJECT_ROOT / 'crypto_prices.db'}")

COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "")

COINGECKO_BASE_URL = (
    "https://pro-api.coingecko.com/api/v3"
    if COINGECKO_API_KEY
    else "https://api.coingecko.com/api/v3"
)

# Seconds to wait between API requests (free tier: ~10-30 req/min)
API_RATE_LIMIT = float(os.getenv("API_RATE_LIMIT", "1.5"))

# Default cryptocurrencies to track
DEFAULT_COINS = [
    "bitcoin",
    "ethereum",
    "binancecoin",
    "solana",
    "cardano",
    "ripple",
    "polkadot",
    "dogecoin",
    "avalanche-2",
    "chainlink",
]

# Default fiat currency for prices
DEFAULT_VS_CURRENCY = "usd"
