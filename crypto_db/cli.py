"""Command-line interface for the crypto prices database."""

import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from crypto_db.config import DEFAULT_COINS, DEFAULT_VS_CURRENCY
from crypto_db.db import CryptoDatabase
from crypto_db.fetcher import (
    get_coin_info,
    get_market_chart,
    get_ohlc,
    parse_market_chart,
    parse_ohlc,
    ping,
)

console = Console()
logger = logging.getLogger("crypto_db")


def _setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


@click.group()
@click.option("--db-url", envvar="DATABASE_URL", default=None, help="Database URL.")
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging.")
@click.pass_context
def main(ctx, db_url, verbose):
    """Historical cryptocurrency prices database."""
    _setup_logging(verbose)
    ctx.ensure_object(dict)
    ctx.obj["db_url"] = db_url


def _get_db(ctx) -> CryptoDatabase:
    return CryptoDatabase(ctx.obj.get("db_url"))


# ---- init ----

@main.command()
@click.pass_context
def init(ctx):
    """Initialize the database (create tables)."""
    db = _get_db(ctx)
    db.close()
    console.print("[green]Database initialized successfully.[/green]")


# ---- add ----

@main.command()
@click.argument("coin_ids", nargs=-1, required=True)
@click.pass_context
def add(ctx, coin_ids):
    """Add coins to track. Accepts CoinGecko IDs (e.g. bitcoin ethereum)."""
    db = _get_db(ctx)
    for coin_id in coin_ids:
        try:
            console.print(f"Fetching info for [cyan]{coin_id}[/cyan]...")
            info = get_coin_info(coin_id)
            coin = db.add_coin(
                coin_id=info["id"],
                symbol=info["symbol"],
                name=info["name"],
            )
            console.print(f"  Added [green]{coin.name}[/green] ({coin.symbol.upper()})")
        except Exception as e:
            console.print(f"  [red]Failed to add {coin_id}: {e}[/red]")
    db.close()


# ---- remove ----

@main.command()
@click.argument("coin_ids", nargs=-1, required=True)
@click.pass_context
def remove(ctx, coin_ids):
    """Remove coins from tracking."""
    db = _get_db(ctx)
    for coin_id in coin_ids:
        if db.remove_coin(coin_id):
            console.print(f"Removed [yellow]{coin_id}[/yellow]")
        else:
            console.print(f"[red]{coin_id} not found in database[/red]")
    db.close()


# ---- list ----

@main.command("list")
@click.pass_context
def list_coins(ctx):
    """List all tracked coins."""
    db = _get_db(ctx)
    coins = db.list_coins()
    if not coins:
        console.print("[yellow]No coins tracked. Use 'add' to start tracking.[/yellow]")
        db.close()
        return

    table = Table(title="Tracked Coins")
    table.add_column("Symbol", style="cyan")
    table.add_column("Name")
    table.add_column("CoinGecko ID", style="dim")
    table.add_column("Added", style="dim")

    for coin in coins:
        table.add_row(
            coin.symbol.upper(),
            coin.name,
            coin.coin_id,
            coin.added_at.strftime("%Y-%m-%d") if coin.added_at else "",
        )
    console.print(table)
    db.close()


# ---- fetch ----

@main.command()
@click.option("--coins", "-c", multiple=True, help="Coin IDs to fetch (default: all tracked).")
@click.option("--days", "-d", default=365, help="Days of history to fetch (default: 365).")
@click.option("--currency", default=DEFAULT_VS_CURRENCY, help="Target currency.")
@click.option("--ohlc/--no-ohlc", default=True, help="Also fetch OHLC data.")
@click.pass_context
def fetch(ctx, coins, days, currency, ohlc):
    """Fetch historical price data from CoinGecko."""
    db = _get_db(ctx)

    if not ping():
        console.print("[red]Cannot reach CoinGecko API. Check your connection.[/red]")
        db.close()
        return

    # Determine which coins to fetch
    if coins:
        coin_ids = list(coins)
    else:
        tracked = db.list_coins()
        if not tracked:
            console.print("[yellow]No coins tracked. Use 'add' first or pass --coins.[/yellow]")
            db.close()
            return
        coin_ids = [c.coin_id for c in tracked]

    console.print(f"Fetching {days} days of data for {len(coin_ids)} coin(s)...\n")

    for coin_id in coin_ids:
        # Ensure coin is tracked
        if not db.get_coin(coin_id):
            try:
                info = get_coin_info(coin_id)
                db.add_coin(info["id"], info["symbol"], info["name"])
            except Exception as e:
                console.print(f"[red]Skipping {coin_id}: {e}[/red]")
                continue

        # Fetch price history
        try:
            console.print(f"[cyan]{coin_id}[/cyan]: fetching price history...")
            data = get_market_chart(coin_id, currency, days)
            records = parse_market_chart(data)
            inserted = db.upsert_prices(coin_id, currency, records)
            console.print(f"  Prices: {inserted} new, {len(records)} total points")
        except Exception as e:
            console.print(f"  [red]Price fetch failed: {e}[/red]")

        # Fetch OHLC
        if ohlc:
            try:
                console.print(f"  Fetching OHLC data...")
                ohlc_days = min(days, 365)
                ohlc_data = get_ohlc(coin_id, currency, ohlc_days)
                ohlc_records = parse_ohlc(ohlc_data)
                ohlc_inserted = db.upsert_ohlc(coin_id, currency, ohlc_records)
                console.print(f"  OHLC: {ohlc_inserted} new, {len(ohlc_records)} total candles")
            except Exception as e:
                console.print(f"  [red]OHLC fetch failed: {e}[/red]")

        console.print()

    console.print("[green]Fetch complete.[/green]")
    db.close()


# ---- fetch-defaults ----

@main.command("fetch-defaults")
@click.option("--days", "-d", default=365, help="Days of history (default: 365).")
@click.option("--currency", default=DEFAULT_VS_CURRENCY, help="Target currency.")
@click.pass_context
def fetch_defaults(ctx, days, currency):
    """Add and fetch data for the default set of popular coins."""
    db = _get_db(ctx)

    if not ping():
        console.print("[red]Cannot reach CoinGecko API.[/red]")
        db.close()
        return

    console.print(f"Fetching {days} days for {len(DEFAULT_COINS)} default coins...\n")

    for coin_id in DEFAULT_COINS:
        # Add coin
        try:
            info = get_coin_info(coin_id)
            db.add_coin(info["id"], info["symbol"], info["name"])
            console.print(f"[cyan]{info['name']}[/cyan] ({info['symbol'].upper()})")
        except Exception as e:
            console.print(f"[red]Skipping {coin_id}: {e}[/red]")
            continue

        # Price data
        try:
            data = get_market_chart(coin_id, currency, days)
            records = parse_market_chart(data)
            inserted = db.upsert_prices(coin_id, currency, records)
            console.print(f"  Prices: {inserted} new records")
        except Exception as e:
            console.print(f"  [red]Price error: {e}[/red]")

        # OHLC data
        try:
            ohlc_data = get_ohlc(coin_id, currency, min(days, 365))
            ohlc_records = parse_ohlc(ohlc_data)
            db.upsert_ohlc(coin_id, currency, ohlc_records)
            console.print(f"  OHLC: {len(ohlc_records)} candles")
        except Exception as e:
            console.print(f"  [red]OHLC error: {e}[/red]")

        console.print()

    console.print("[green]Default coins loaded.[/green]")
    db.close()


# ---- prices ----

@main.command()
@click.argument("coin_id")
@click.option("--days", "-d", default=30, help="Show last N days (default: 30).")
@click.option("--currency", default=DEFAULT_VS_CURRENCY)
@click.option("--limit", "-n", default=None, type=int, help="Max rows to show.")
@click.pass_context
def prices(ctx, coin_id, days, currency, limit):
    """Show stored price history for a coin."""
    db = _get_db(ctx)
    start = datetime.utcnow() - timedelta(days=days)
    records = db.get_prices(coin_id, currency, start=start, limit=limit)

    if not records:
        console.print(f"[yellow]No price data for {coin_id}. Run 'fetch' first.[/yellow]")
        db.close()
        return

    table = Table(title=f"{coin_id.upper()} Price History (last {days} days)")
    table.add_column("Date", style="dim")
    table.add_column("Price", justify="right", style="green")
    table.add_column("Market Cap", justify="right")
    table.add_column("Volume", justify="right")

    for rec in records:
        table.add_row(
            rec.timestamp.strftime("%Y-%m-%d %H:%M"),
            f"${rec.price:,.2f}",
            f"${rec.market_cap:,.0f}" if rec.market_cap else "-",
            f"${rec.total_volume:,.0f}" if rec.total_volume else "-",
        )
    console.print(table)
    db.close()


# ---- stats ----

@main.command()
@click.argument("coin_id")
@click.option("--days", "-d", default=None, type=int, help="Limit to last N days.")
@click.option("--currency", default=DEFAULT_VS_CURRENCY)
@click.pass_context
def stats(ctx, coin_id, days, currency):
    """Show price statistics for a coin."""
    db = _get_db(ctx)
    start = datetime.utcnow() - timedelta(days=days) if days else None
    s = db.get_price_stats(coin_id, currency, start=start)

    if not s:
        console.print(f"[yellow]No data for {coin_id}.[/yellow]")
        db.close()
        return

    table = Table(title=f"{coin_id.upper()} Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")

    table.add_row("Min Price", f"${s['min_price']:,.2f}")
    table.add_row("Max Price", f"${s['max_price']:,.2f}")
    table.add_row("Avg Price", f"${s['avg_price']:,.2f}")
    table.add_row("Data Points", f"{s['data_points']:,}")
    table.add_row("Earliest", s["earliest"].strftime("%Y-%m-%d %H:%M"))
    table.add_row("Latest", s["latest"].strftime("%Y-%m-%d %H:%M"))

    console.print(table)
    db.close()


# ---- export ----

@main.command()
@click.argument("coin_id")
@click.option("--output", "-o", default=None, help="Output file path (default: stdout).")
@click.option("--currency", default=DEFAULT_VS_CURRENCY)
@click.option("--days", "-d", default=None, type=int, help="Limit to last N days.")
@click.pass_context
def export(ctx, coin_id, output, currency, days):
    """Export price data as CSV."""
    db = _get_db(ctx)
    start = datetime.utcnow() - timedelta(days=days) if days else None
    csv_data = db.export_prices_csv(coin_id, currency, start=start)

    if output:
        Path(output).write_text(csv_data)
        console.print(f"[green]Exported to {output}[/green]")
    else:
        click.echo(csv_data)
    db.close()


# ---- summary ----

@main.command()
@click.pass_context
def summary(ctx):
    """Show a summary of all stored data."""
    db = _get_db(ctx)
    s = db.get_database_summary()

    console.print(f"\n[bold]Database Summary[/bold]")
    console.print(f"  Tracked coins: {s['tracked_coins']}")
    console.print(f"  Total price records: {s['total_price_records']:,}")
    console.print(f"  Total OHLC records: {s['total_ohlc_records']:,}\n")

    if s["coins"]:
        table = Table(title="Per-Coin Breakdown")
        table.add_column("Symbol", style="cyan")
        table.add_column("Name")
        table.add_column("Prices", justify="right")
        table.add_column("OHLC", justify="right")
        table.add_column("Latest Price", justify="right", style="green")
        table.add_column("Last Updated", style="dim")

        for c in s["coins"]:
            table.add_row(
                c["symbol"].upper(),
                c["name"],
                f"{c['price_records']:,}",
                f"{c['ohlc_records']:,}",
                f"${c['latest_price']:,.2f}" if c["latest_price"] else "-",
                c["latest_timestamp"].strftime("%Y-%m-%d %H:%M") if c["latest_timestamp"] else "-",
            )
        console.print(table)

    db.close()


if __name__ == "__main__":
    main()
