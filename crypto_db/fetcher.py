"""Fetch historical crypto price data from the CoinGecko API."""

import logging
import time
from datetime import datetime

import requests

from crypto_db.config import API_RATE_LIMIT, COINGECKO_API_KEY, COINGECKO_BASE_URL

logger = logging.getLogger(__name__)

SESSION = requests.Session()
if COINGECKO_API_KEY:
    SESSION.headers.update({"x-cg-pro-api-key": COINGECKO_API_KEY})

_last_request_time = 0.0


def _rate_limit():
    """Enforce rate limiting between API requests."""
    global _last_request_time
    elapsed = time.time() - _last_request_time
    if elapsed < API_RATE_LIMIT:
        time.sleep(API_RATE_LIMIT - elapsed)
    _last_request_time = time.time()


def _get(endpoint: str, params: dict | None = None) -> dict | list:
    """Make a rate-limited GET request to CoinGecko."""
    _rate_limit()
    url = f"{COINGECKO_BASE_URL}{endpoint}"
    resp = SESSION.get(url, params=params or {}, timeout=30)
    resp.raise_for_status()
    return resp.json()


def ping() -> bool:
    """Check if the CoinGecko API is reachable."""
    try:
        data = _get("/ping")
        return "gecko_says" in data
    except Exception:
        return False


def get_coin_list() -> list[dict]:
    """Fetch the full list of coins supported by CoinGecko.

    Returns a list of dicts with keys: id, symbol, name.
    """
    return _get("/coins/list")


def get_coin_info(coin_id: str) -> dict:
    """Fetch metadata for a single coin."""
    return _get(f"/coins/{coin_id}", params={
        "localization": "false",
        "tickers": "false",
        "community_data": "false",
        "developer_data": "false",
    })


def get_market_chart(
    coin_id: str,
    vs_currency: str = "usd",
    days: int | str = 365,
) -> dict:
    """Fetch historical market data (price, market cap, volume).

    Args:
        coin_id: CoinGecko coin identifier (e.g. "bitcoin").
        vs_currency: Target currency (e.g. "usd").
        days: Number of days of history. Use "max" for all available data.

    Returns:
        Dict with keys: prices, market_caps, total_volumes.
        Each value is a list of [timestamp_ms, value] pairs.
    """
    return _get(f"/coins/{coin_id}/market_chart", params={
        "vs_currency": vs_currency,
        "days": str(days),
    })


def get_market_chart_range(
    coin_id: str,
    vs_currency: str = "usd",
    from_ts: int | None = None,
    to_ts: int | None = None,
) -> dict:
    """Fetch historical market data for a specific date range.

    Args:
        coin_id: CoinGecko coin identifier.
        vs_currency: Target currency.
        from_ts: Start timestamp (Unix seconds).
        to_ts: End timestamp (Unix seconds).

    Returns:
        Dict with keys: prices, market_caps, total_volumes.
    """
    params = {"vs_currency": vs_currency}
    if from_ts is not None:
        params["from"] = str(from_ts)
    if to_ts is not None:
        params["to"] = str(to_ts)
    return _get(f"/coins/{coin_id}/market_chart/range", params=params)


def get_ohlc(
    coin_id: str,
    vs_currency: str = "usd",
    days: int | str = 365,
) -> list[list]:
    """Fetch OHLC candle data.

    Args:
        coin_id: CoinGecko coin identifier.
        vs_currency: Target currency.
        days: 1, 7, 14, 30, 90, 180, 365, or "max".

    Returns:
        List of [timestamp_ms, open, high, low, close].
    """
    return _get(f"/coins/{coin_id}/ohlc", params={
        "vs_currency": vs_currency,
        "days": str(days),
    })


def get_current_prices(
    coin_ids: list[str],
    vs_currencies: str = "usd",
) -> dict:
    """Fetch current prices for multiple coins.

    Args:
        coin_ids: List of CoinGecko coin identifiers.
        vs_currencies: Comma-separated target currencies.

    Returns:
        Dict mapping coin_id -> {currency: price}.
    """
    return _get("/simple/price", params={
        "ids": ",".join(coin_ids),
        "vs_currencies": vs_currencies,
        "include_market_cap": "true",
        "include_24hr_vol": "true",
        "include_last_updated_at": "true",
    })


def parse_market_chart(data: dict) -> list[dict]:
    """Parse market chart API response into a list of price records.

    Returns:
        List of dicts with keys: timestamp, price, market_cap, total_volume.
    """
    prices = data.get("prices", [])
    market_caps = data.get("market_caps", [])
    volumes = data.get("total_volumes", [])

    # Build lookup dicts keyed by timestamp
    cap_map = {int(ts): val for ts, val in market_caps}
    vol_map = {int(ts): val for ts, val in volumes}

    records = []
    for ts_ms, price in prices:
        ts = int(ts_ms)
        records.append({
            "timestamp": datetime.utcfromtimestamp(ts / 1000),
            "price": price,
            "market_cap": cap_map.get(ts),
            "total_volume": vol_map.get(ts),
        })
    return records


def parse_ohlc(data: list[list]) -> list[dict]:
    """Parse OHLC API response into a list of candle records.

    Returns:
        List of dicts with keys: timestamp, open, high, low, close.
    """
    records = []
    for candle in data:
        ts_ms, o, h, l, c = candle
        records.append({
            "timestamp": datetime.utcfromtimestamp(ts_ms / 1000),
            "open": o,
            "high": h,
            "low": l,
            "close": c,
        })
    return records
