"""Tests for the CoinGecko API data parsers."""

from datetime import datetime

from crypto_db.fetcher import parse_market_chart, parse_ohlc


class TestParseMarketChart:
    def test_parse_basic(self):
        data = {
            "prices": [
                [1704067200000, 42000.0],
                [1704153600000, 43000.0],
            ],
            "market_caps": [
                [1704067200000, 800_000_000_000],
                [1704153600000, 820_000_000_000],
            ],
            "total_volumes": [
                [1704067200000, 20_000_000_000],
                [1704153600000, 22_000_000_000],
            ],
        }
        records = parse_market_chart(data)
        assert len(records) == 2
        assert records[0]["price"] == 42000.0
        assert records[0]["market_cap"] == 800_000_000_000
        assert records[0]["total_volume"] == 20_000_000_000
        assert isinstance(records[0]["timestamp"], datetime)

    def test_parse_empty(self):
        data = {"prices": [], "market_caps": [], "total_volumes": []}
        assert parse_market_chart(data) == []

    def test_parse_missing_keys(self):
        data = {"prices": [[1704067200000, 42000.0]]}
        records = parse_market_chart(data)
        assert len(records) == 1
        assert records[0]["market_cap"] is None
        assert records[0]["total_volume"] is None


class TestParseOHLC:
    def test_parse_basic(self):
        data = [
            [1704067200000, 42000.0, 43000.0, 41500.0, 42500.0],
            [1704153600000, 42500.0, 44000.0, 42000.0, 43500.0],
        ]
        records = parse_ohlc(data)
        assert len(records) == 2
        assert records[0]["open"] == 42000.0
        assert records[0]["high"] == 43000.0
        assert records[0]["low"] == 41500.0
        assert records[0]["close"] == 42500.0
        assert isinstance(records[0]["timestamp"], datetime)

    def test_parse_empty(self):
        assert parse_ohlc([]) == []
