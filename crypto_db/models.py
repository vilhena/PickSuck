"""SQLAlchemy database models for historical crypto prices."""

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from crypto_db.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


class Coin(Base):
    """Metadata about a tracked cryptocurrency."""

    __tablename__ = "coins"

    id = Column(Integer, primary_key=True, autoincrement=True)
    coin_id = Column(String, unique=True, nullable=False, index=True)
    symbol = Column(String, nullable=False)
    name = Column(String, nullable=False)
    added_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<Coin {self.symbol.upper()} ({self.coin_id})>"


class PriceHistory(Base):
    """Historical price data for a cryptocurrency."""

    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    coin_id = Column(String, nullable=False, index=True)
    vs_currency = Column(String, nullable=False, default="usd")
    timestamp = Column(DateTime, nullable=False)
    price = Column(Float, nullable=False)
    market_cap = Column(Float, nullable=True)
    total_volume = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("coin_id", "vs_currency", "timestamp", name="uq_price_point"),
        Index("ix_coin_currency_time", "coin_id", "vs_currency", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<Price {self.coin_id} @ {self.timestamp}: {self.price}>"


class OHLCHistory(Base):
    """OHLC (Open/High/Low/Close) candle data."""

    __tablename__ = "ohlc_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    coin_id = Column(String, nullable=False, index=True)
    vs_currency = Column(String, nullable=False, default="usd")
    timestamp = Column(DateTime, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)

    __table_args__ = (
        UniqueConstraint("coin_id", "vs_currency", "timestamp", name="uq_ohlc_point"),
        Index("ix_ohlc_coin_currency_time", "coin_id", "vs_currency", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<OHLC {self.coin_id} @ {self.timestamp}: O={self.open} C={self.close}>"


def get_engine(url: str | None = None):
    """Create a SQLAlchemy engine."""
    return create_engine(url or DATABASE_URL, echo=False)


def get_session(url: str | None = None) -> Session:
    """Create a new database session."""
    engine = get_engine(url)
    session_factory = sessionmaker(bind=engine)
    return session_factory()


def init_db(url: str | None = None):
    """Create all tables in the database."""
    engine = get_engine(url)
    Base.metadata.create_all(engine)
    return engine
