# Crypto Prices Database

A Python CLI tool to build and maintain a local historical cryptocurrency prices database. Fetches data from the [CoinGecko API](https://www.coingecko.com/en/api) and stores it in a SQLite (or PostgreSQL) database using SQLAlchemy.

## Features

- **Historical price data** — daily prices, market cap, and volume
- **OHLC candle data** — open/high/low/close for charting
- **10 default coins** — Bitcoin, Ethereum, Solana, Cardano, and more
- **Flexible storage** — SQLite by default, PostgreSQL supported
- **CSV export** — export any coin's price history
- **Statistics** — min, max, avg prices and data point counts
- **Rate-limited** — respects CoinGecko free tier limits

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Initialize the database
python -m crypto_db.cli init

# Add coins to track
python -m crypto_db.cli add bitcoin ethereum solana

# Fetch 1 year of historical data
python -m crypto_db.cli fetch --days 365

# Or load all 10 default coins at once
python -m crypto_db.cli fetch-defaults --days 365

# View stored prices
python -m crypto_db.cli prices bitcoin --days 30

# View statistics
python -m crypto_db.cli stats bitcoin

# Export to CSV
python -m crypto_db.cli export bitcoin -o bitcoin_prices.csv

# See database summary
python -m crypto_db.cli summary
```

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd PickSuck

# Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Or install as a package
pip install -e .
```

## Configuration

Copy `.env.example` to `.env` and edit as needed:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///crypto_prices.db` | Database connection string |
| `COINGECKO_API_KEY` | *(empty)* | Optional CoinGecko Pro API key |
| `API_RATE_LIMIT` | `1.5` | Seconds between API requests |

## CLI Commands

| Command | Description |
|---|---|
| `init` | Create database tables |
| `add <coin_ids...>` | Add coins to track |
| `remove <coin_ids...>` | Remove coins from tracking |
| `list` | List all tracked coins |
| `fetch` | Fetch price data for tracked coins |
| `fetch-defaults` | Add and fetch 10 popular coins |
| `prices <coin_id>` | Show price history table |
| `stats <coin_id>` | Show price statistics |
| `export <coin_id>` | Export prices as CSV |
| `summary` | Show database overview |

All commands support `--help` for detailed options.

## Database Schema

### `coins` — tracked cryptocurrency metadata
- `coin_id` (unique), `symbol`, `name`, `added_at`

### `price_history` — daily price snapshots
- `coin_id`, `vs_currency`, `timestamp`, `price`, `market_cap`, `total_volume`

### `ohlc_history` — OHLC candle data
- `coin_id`, `vs_currency`, `timestamp`, `open`, `high`, `low`, `close`

## Python API

```python
from crypto_db.db import CryptoDatabase
from crypto_db.fetcher import get_market_chart, parse_market_chart

# Initialize
db = CryptoDatabase()

# Add a coin
db.add_coin("bitcoin", "btc", "Bitcoin")

# Fetch and store data
data = get_market_chart("bitcoin", "usd", days=365)
records = parse_market_chart(data)
db.upsert_prices("bitcoin", "usd", records)

# Query
prices = db.get_prices("bitcoin", "usd")
stats = db.get_price_stats("bitcoin")
latest = db.get_latest_price("bitcoin")

# Export
csv_data = db.export_prices_csv("bitcoin")
```

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## Project Structure

```
PickSuck/
├── crypto_db/
│   ├── __init__.py      # Package version
│   ├── config.py        # Environment-based configuration
│   ├── models.py        # SQLAlchemy models and DB setup
│   ├── fetcher.py       # CoinGecko API client
│   ├── db.py            # Database manager (CRUD operations)
│   └── cli.py           # Click-based CLI interface
├── tests/
│   ├── test_models.py   # Database and manager tests
│   └── test_fetcher.py  # API parser tests
├── .env.example         # Environment variable template
├── .gitignore
├── pyproject.toml       # Package metadata
├── requirements.txt
└── README.md
```
