"""Database manager for storing and querying historical crypto data."""

import logging
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from crypto_db.models import Base, Coin, OHLCHistory, PriceHistory, get_engine

logger = logging.getLogger(__name__)


class CryptoDatabase:
    """High-level interface for the crypto prices database."""

    def __init__(self, url: str | None = None):
        self.engine = get_engine(url)
        Base.metadata.create_all(self.engine)
        self._session = sessionmaker(bind=self.engine)()

    @property
    def session(self):
        return self._session

    def close(self):
        self._session.close()

    # ---- Coin management ----

    def add_coin(self, coin_id: str, symbol: str, name: str) -> Coin:
        """Add or update a tracked coin."""
        existing = self._session.query(Coin).filter_by(coin_id=coin_id).first()
        if existing:
            existing.symbol = symbol
            existing.name = name
        else:
            existing = Coin(coin_id=coin_id, symbol=symbol, name=name)
            self._session.add(existing)
        self._session.commit()
        return existing

    def get_coin(self, coin_id: str) -> Coin | None:
        return self._session.query(Coin).filter_by(coin_id=coin_id).first()

    def list_coins(self) -> list[Coin]:
        return self._session.query(Coin).order_by(Coin.symbol).all()

    def remove_coin(self, coin_id: str) -> bool:
        coin = self.get_coin(coin_id)
        if coin:
            self._session.delete(coin)
            self._session.commit()
            return True
        return False

    # ---- Price history ----

    def upsert_prices(
        self,
        coin_id: str,
        vs_currency: str,
        records: list[dict],
    ) -> int:
        """Insert price records, skipping duplicates.

        Args:
            coin_id: CoinGecko coin identifier.
            vs_currency: Target currency.
            records: List of dicts with keys: timestamp, price, market_cap, total_volume.

        Returns:
            Number of new records inserted.
        """
        if not records:
            return 0

        inserted = 0
        for rec in records:
            existing = (
                self._session.query(PriceHistory)
                .filter_by(
                    coin_id=coin_id,
                    vs_currency=vs_currency,
                    timestamp=rec["timestamp"],
                )
                .first()
            )
            if existing:
                existing.price = rec["price"]
                existing.market_cap = rec.get("market_cap")
                existing.total_volume = rec.get("total_volume")
            else:
                self._session.add(PriceHistory(
                    coin_id=coin_id,
                    vs_currency=vs_currency,
                    timestamp=rec["timestamp"],
                    price=rec["price"],
                    market_cap=rec.get("market_cap"),
                    total_volume=rec.get("total_volume"),
                ))
                inserted += 1

        self._session.commit()
        return inserted

    def get_prices(
        self,
        coin_id: str,
        vs_currency: str = "usd",
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[PriceHistory]:
        """Query price history for a coin."""
        q = (
            self._session.query(PriceHistory)
            .filter_by(coin_id=coin_id, vs_currency=vs_currency)
        )
        if start:
            q = q.filter(PriceHistory.timestamp >= start)
        if end:
            q = q.filter(PriceHistory.timestamp <= end)
        q = q.order_by(PriceHistory.timestamp)
        if limit:
            q = q.limit(limit)
        return q.all()

    def get_latest_price(self, coin_id: str, vs_currency: str = "usd") -> PriceHistory | None:
        """Get the most recent price record for a coin."""
        return (
            self._session.query(PriceHistory)
            .filter_by(coin_id=coin_id, vs_currency=vs_currency)
            .order_by(PriceHistory.timestamp.desc())
            .first()
        )

    def get_price_stats(
        self,
        coin_id: str,
        vs_currency: str = "usd",
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict | None:
        """Get aggregate price statistics for a coin."""
        q = (
            self._session.query(
                func.min(PriceHistory.price).label("min_price"),
                func.max(PriceHistory.price).label("max_price"),
                func.avg(PriceHistory.price).label("avg_price"),
                func.count(PriceHistory.id).label("data_points"),
                func.min(PriceHistory.timestamp).label("earliest"),
                func.max(PriceHistory.timestamp).label("latest"),
            )
            .filter_by(coin_id=coin_id, vs_currency=vs_currency)
        )
        if start:
            q = q.filter(PriceHistory.timestamp >= start)
        if end:
            q = q.filter(PriceHistory.timestamp <= end)

        row = q.first()
        if not row or row.data_points == 0:
            return None
        return {
            "min_price": row.min_price,
            "max_price": row.max_price,
            "avg_price": row.avg_price,
            "data_points": row.data_points,
            "earliest": row.earliest,
            "latest": row.latest,
        }

    # ---- OHLC history ----

    def upsert_ohlc(
        self,
        coin_id: str,
        vs_currency: str,
        records: list[dict],
    ) -> int:
        """Insert OHLC records, skipping duplicates.

        Returns:
            Number of new records inserted.
        """
        if not records:
            return 0

        inserted = 0
        for rec in records:
            existing = (
                self._session.query(OHLCHistory)
                .filter_by(
                    coin_id=coin_id,
                    vs_currency=vs_currency,
                    timestamp=rec["timestamp"],
                )
                .first()
            )
            if existing:
                existing.open = rec["open"]
                existing.high = rec["high"]
                existing.low = rec["low"]
                existing.close = rec["close"]
            else:
                self._session.add(OHLCHistory(
                    coin_id=coin_id,
                    vs_currency=vs_currency,
                    timestamp=rec["timestamp"],
                    open=rec["open"],
                    high=rec["high"],
                    low=rec["low"],
                    close=rec["close"],
                ))
                inserted += 1

        self._session.commit()
        return inserted

    def get_ohlc(
        self,
        coin_id: str,
        vs_currency: str = "usd",
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
    ) -> list[OHLCHistory]:
        """Query OHLC history for a coin."""
        q = (
            self._session.query(OHLCHistory)
            .filter_by(coin_id=coin_id, vs_currency=vs_currency)
        )
        if start:
            q = q.filter(OHLCHistory.timestamp >= start)
        if end:
            q = q.filter(OHLCHistory.timestamp <= end)
        q = q.order_by(OHLCHistory.timestamp)
        if limit:
            q = q.limit(limit)
        return q.all()

    # ---- Summaries ----

    def get_database_summary(self) -> dict:
        """Get a summary of all data stored in the database."""
        coins = self.list_coins()
        total_prices = self._session.query(func.count(PriceHistory.id)).scalar()
        total_ohlc = self._session.query(func.count(OHLCHistory.id)).scalar()

        coin_summaries = []
        for coin in coins:
            price_count = (
                self._session.query(func.count(PriceHistory.id))
                .filter_by(coin_id=coin.coin_id)
                .scalar()
            )
            ohlc_count = (
                self._session.query(func.count(OHLCHistory.id))
                .filter_by(coin_id=coin.coin_id)
                .scalar()
            )
            latest = self.get_latest_price(coin.coin_id)
            coin_summaries.append({
                "coin_id": coin.coin_id,
                "symbol": coin.symbol,
                "name": coin.name,
                "price_records": price_count,
                "ohlc_records": ohlc_count,
                "latest_price": latest.price if latest else None,
                "latest_timestamp": latest.timestamp if latest else None,
            })

        return {
            "tracked_coins": len(coins),
            "total_price_records": total_prices,
            "total_ohlc_records": total_ohlc,
            "coins": coin_summaries,
        }

    def export_prices_csv(
        self,
        coin_id: str,
        vs_currency: str = "usd",
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> str:
        """Export price history as CSV string."""
        prices = self.get_prices(coin_id, vs_currency, start, end)
        lines = ["timestamp,price,market_cap,total_volume"]
        for p in prices:
            lines.append(
                f"{p.timestamp.isoformat()},{p.price},{p.market_cap or ''},{p.total_volume or ''}"
            )
        return "\n".join(lines)
