"""Tests for database models and CryptoDatabase manager."""

from datetime import datetime, timedelta

import pytest

from crypto_db.db import CryptoDatabase
from crypto_db.models import Base, Coin, PriceHistory, OHLCHistory


@pytest.fixture
def db():
    """Create an in-memory database for testing."""
    database = CryptoDatabase(url="sqlite:///:memory:")
    yield database
    database.close()


class TestCoinManagement:
    def test_add_coin(self, db):
        coin = db.add_coin("bitcoin", "btc", "Bitcoin")
        assert coin.coin_id == "bitcoin"
        assert coin.symbol == "btc"
        assert coin.name == "Bitcoin"

    def test_add_coin_updates_existing(self, db):
        db.add_coin("bitcoin", "btc", "Bitcoin")
        updated = db.add_coin("bitcoin", "btc", "Bitcoin Updated")
        assert updated.name == "Bitcoin Updated"
        assert len(db.list_coins()) == 1

    def test_get_coin(self, db):
        db.add_coin("bitcoin", "btc", "Bitcoin")
        coin = db.get_coin("bitcoin")
        assert coin is not None
        assert coin.symbol == "btc"

    def test_get_coin_not_found(self, db):
        assert db.get_coin("nonexistent") is None

    def test_list_coins(self, db):
        db.add_coin("bitcoin", "btc", "Bitcoin")
        db.add_coin("ethereum", "eth", "Ethereum")
        coins = db.list_coins()
        assert len(coins) == 2
        # Should be ordered by symbol
        assert coins[0].symbol == "btc"
        assert coins[1].symbol == "eth"

    def test_remove_coin(self, db):
        db.add_coin("bitcoin", "btc", "Bitcoin")
        assert db.remove_coin("bitcoin") is True
        assert db.get_coin("bitcoin") is None

    def test_remove_coin_not_found(self, db):
        assert db.remove_coin("nonexistent") is False


class TestPriceHistory:
    def _make_records(self, count=5, base_price=50000.0):
        now = datetime.utcnow()
        return [
            {
                "timestamp": now - timedelta(days=count - i),
                "price": base_price + i * 100,
                "market_cap": 1_000_000_000_000 + i * 1_000_000,
                "total_volume": 50_000_000_000 + i * 500_000,
            }
            for i in range(count)
        ]

    def test_upsert_prices(self, db):
        records = self._make_records(5)
        inserted = db.upsert_prices("bitcoin", "usd", records)
        assert inserted == 5

    def test_upsert_prices_no_duplicates(self, db):
        records = self._make_records(5)
        db.upsert_prices("bitcoin", "usd", records)
        inserted_again = db.upsert_prices("bitcoin", "usd", records)
        assert inserted_again == 0

    def test_upsert_prices_empty(self, db):
        assert db.upsert_prices("bitcoin", "usd", []) == 0

    def test_get_prices(self, db):
        records = self._make_records(10)
        db.upsert_prices("bitcoin", "usd", records)
        prices = db.get_prices("bitcoin", "usd")
        assert len(prices) == 10
        # Should be ordered by timestamp
        assert prices[0].timestamp < prices[-1].timestamp

    def test_get_prices_with_date_range(self, db):
        records = self._make_records(10)
        db.upsert_prices("bitcoin", "usd", records)
        start = datetime.utcnow() - timedelta(days=5)
        prices = db.get_prices("bitcoin", "usd", start=start)
        assert len(prices) < 10
        for p in prices:
            assert p.timestamp >= start

    def test_get_prices_with_limit(self, db):
        records = self._make_records(10)
        db.upsert_prices("bitcoin", "usd", records)
        prices = db.get_prices("bitcoin", "usd", limit=3)
        assert len(prices) == 3

    def test_get_latest_price(self, db):
        records = self._make_records(5)
        db.upsert_prices("bitcoin", "usd", records)
        latest = db.get_latest_price("bitcoin", "usd")
        assert latest is not None
        assert latest.price == records[-1]["price"]

    def test_get_latest_price_no_data(self, db):
        assert db.get_latest_price("bitcoin") is None

    def test_get_price_stats(self, db):
        records = self._make_records(5, base_price=100.0)
        db.upsert_prices("bitcoin", "usd", records)
        stats = db.get_price_stats("bitcoin", "usd")
        assert stats is not None
        assert stats["data_points"] == 5
        assert stats["min_price"] == 100.0
        assert stats["max_price"] == 500.0

    def test_get_price_stats_no_data(self, db):
        assert db.get_price_stats("bitcoin") is None


class TestOHLCHistory:
    def _make_ohlc_records(self, count=5):
        now = datetime.utcnow()
        return [
            {
                "timestamp": now - timedelta(days=count - i),
                "open": 50000.0 + i * 100,
                "high": 51000.0 + i * 100,
                "low": 49000.0 + i * 100,
                "close": 50500.0 + i * 100,
            }
            for i in range(count)
        ]

    def test_upsert_ohlc(self, db):
        records = self._make_ohlc_records(5)
        inserted = db.upsert_ohlc("bitcoin", "usd", records)
        assert inserted == 5

    def test_upsert_ohlc_no_duplicates(self, db):
        records = self._make_ohlc_records(5)
        db.upsert_ohlc("bitcoin", "usd", records)
        inserted_again = db.upsert_ohlc("bitcoin", "usd", records)
        assert inserted_again == 0

    def test_get_ohlc(self, db):
        records = self._make_ohlc_records(5)
        db.upsert_ohlc("bitcoin", "usd", records)
        ohlc = db.get_ohlc("bitcoin", "usd")
        assert len(ohlc) == 5
        assert ohlc[0].timestamp < ohlc[-1].timestamp


class TestDatabaseSummary:
    def test_summary_empty(self, db):
        s = db.get_database_summary()
        assert s["tracked_coins"] == 0
        assert s["total_price_records"] == 0

    def test_summary_with_data(self, db):
        db.add_coin("bitcoin", "btc", "Bitcoin")
        now = datetime.utcnow()
        records = [
            {
                "timestamp": now - timedelta(days=1),
                "price": 50000.0,
                "market_cap": 1e12,
                "total_volume": 5e10,
            }
        ]
        db.upsert_prices("bitcoin", "usd", records)
        s = db.get_database_summary()
        assert s["tracked_coins"] == 1
        assert s["total_price_records"] == 1
        assert len(s["coins"]) == 1
        assert s["coins"][0]["latest_price"] == 50000.0

    def test_export_csv(self, db):
        db.add_coin("bitcoin", "btc", "Bitcoin")
        now = datetime.utcnow()
        records = [
            {"timestamp": now, "price": 50000.0, "market_cap": 1e12, "total_volume": 5e10}
        ]
        db.upsert_prices("bitcoin", "usd", records)
        csv = db.export_prices_csv("bitcoin")
        lines = csv.strip().split("\n")
        assert lines[0] == "timestamp,price,market_cap,total_volume"
        assert len(lines) == 2
