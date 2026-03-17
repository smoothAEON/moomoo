"""
CLI entrypoint for moomoo_client.

Run with:
    python -m src.moomoo_client.cli.main <command> [options]

Or, if installed as a package:
    moomoo-client <command> [options]

Commands
--------
fetch-history   — Historical candles for a symbol
fetch-quote     — Market snapshot for one or more symbols
fetch-accounts  — List all trading accounts
fetch-positions — Current open positions
fetch-funds     — Account balance / funds info
"""

import sys
import logging
from pathlib import Path
from typing import Optional

import click
import pandas as pd
from tabulate import tabulate

from moomoo_client.config import Settings
from moomoo_client.logging_config import configure_logging
from moomoo_client.exceptions import MoomooClientError
from moomoo_client.connection.quote_context import QuoteContextManager
from moomoo_client.connection.trade_context import TradeContextManager
from moomoo_client.services.market_data_service import MarketDataService
from moomoo_client.services.account_service import AccountService
from moomoo_client.utils.io_utils import save_dataframe

log = logging.getLogger(__name__)


# ── Shared output options ─────────────────────────────────────────────────────

_output_options = [
    click.option(
        "--output",
        type=click.Choice(["table", "csv", "parquet"], case_sensitive=False),
        default="table",
        show_default=True,
        help="Output format.",
    ),
    click.option(
        "--output-path",
        default=None,
        type=click.Path(),
        help="File path for csv/parquet output.  Defaults to data/<auto-name>.",
    ),
]


def add_output_options(func):
    """Decorator that adds shared --output and --output-path options."""
    for opt in reversed(_output_options):
        func = opt(func)
    return func


def _print_df(df: pd.DataFrame, title: str) -> None:
    """Print a DataFrame to stdout as a readable table."""
    if df is None or df.empty:
        click.echo(f"[{title}] No data returned.")
        return
    click.echo(f"\n{'─' * 60}")
    click.echo(f"  {title}  ({len(df)} rows)")
    click.echo(f"{'─' * 60}")
    click.echo(tabulate(df, headers="keys", tablefmt="simple", showindex=False))
    click.echo()


def _handle_output(
    df: pd.DataFrame,
    title: str,
    output: str,
    output_path: Optional[str],
    settings: Settings,
    auto_filename: str,
) -> None:
    """Route DataFrame to table print or file save based on --output flag."""
    if output == "table":
        _print_df(df, title)
    else:
        if output_path:
            path = Path(output_path)
            save_dataframe(df, path.parent, path.stem, fmt=output)
        else:
            save_dataframe(df, settings.output_dir, auto_filename, fmt=output)


# ── CLI group ─────────────────────────────────────────────────────────────────

@click.group()
@click.option(
    "--env-file",
    default=None,
    type=click.Path(exists=False),
    help="Path to .env file.  Defaults to .env in current directory.",
)
@click.pass_context
def cli(ctx: click.Context, env_file: Optional[str]) -> None:
    """moomoo-client — market data and account fetcher via the moomoo OpenAPI."""
    ctx.ensure_object(dict)
    settings = Settings.from_env(env_file=env_file)
    configure_logging(level=settings.log_level)
    settings.ensure_output_dir()
    ctx.obj["settings"] = settings


# ── fetch-history ─────────────────────────────────────────────────────────────

@cli.command("fetch-history")
@click.option("--symbol", required=True, help="Symbol code, e.g. US.NVDA")
@click.option("--start", required=True, help="Start date YYYY-MM-DD")
@click.option("--end", required=True, help="End date YYYY-MM-DD")
@click.option(
    "--ktype",
    default="K_DAY",
    show_default=True,
    type=click.Choice(
        ["K_1M", "K_5M", "K_15M", "K_30M", "K_60M", "K_DAY", "K_WEEK", "K_MON"],
        case_sensitive=False,
    ),
    help="Candle period.",
)
@click.option(
    "--autype",
    default="qfq",
    show_default=True,
    type=click.Choice(["NONE", "qfq", "hfq"], case_sensitive=False),
    help="Price adjustment mode.",
)
@click.option("--enrich", is_flag=True, default=False, help="Add technical indicators.")
@add_output_options
@click.pass_context
def fetch_history(
    ctx: click.Context,
    symbol: str,
    start: str,
    end: str,
    ktype: str,
    autype: str,
    enrich: bool,
    output: str,
    output_path: Optional[str],
) -> None:
    """Fetch historical candles for a symbol."""
    settings: Settings = ctx.obj["settings"]

    try:
        with QuoteContextManager(settings) as qctx:
            svc = MarketDataService(qctx, settings)
            df = svc.get_history_kline(
                symbol=symbol,
                start=start,
                end=end,
                ktype=ktype,
                autype=autype,
            )
            if enrich and not df.empty:
                df = svc.enrich_with_indicators(df)

        auto_name = f"{symbol.replace('.', '_')}_{ktype}_{start}_{end}"
        _handle_output(df, f"History: {symbol} {ktype}", output, output_path, settings, auto_name)

    except MoomooClientError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(1)


# ── fetch-quote ───────────────────────────────────────────────────────────────

@cli.command("fetch-quote")
@click.option(
    "--symbols",
    required=False,
    multiple=True,
    help="One or more symbol codes.  Repeatable: --symbols US.NVDA --symbols US.AAPL",
)
@add_output_options
@click.pass_context
def fetch_quote(
    ctx: click.Context,
    symbols: tuple[str, ...],
    output: str,
    output_path: Optional[str],
) -> None:
    """Fetch current quote snapshot for one or more symbols."""
    settings: Settings = ctx.obj["settings"]

    symbol_list = list(symbols) if symbols else settings.default_symbols
    if not symbol_list:
        click.echo("ERROR: No symbols specified and MOOMOO_DEFAULT_SYMBOLS is empty.", err=True)
        sys.exit(1)

    try:
        with QuoteContextManager(settings) as qctx:
            svc = MarketDataService(qctx, settings)
            df = svc.get_market_snapshot(symbol_list)

        _handle_output(df, "Market Snapshot", output, output_path, settings, "snapshot")

    except MoomooClientError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(1)


# ── fetch-accounts ────────────────────────────────────────────────────────────

@cli.command("fetch-accounts")
@add_output_options
@click.pass_context
def fetch_accounts(
    ctx: click.Context,
    output: str,
    output_path: Optional[str],
) -> None:
    """List all trading accounts accessible under the current OpenD login."""
    settings: Settings = ctx.obj["settings"]

    try:
        with TradeContextManager(settings) as tctx:
            svc = AccountService(tctx, settings)
            df = svc.get_account_list()

        _handle_output(df, "Accounts", output, output_path, settings, "accounts")

    except MoomooClientError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(1)


# ── fetch-positions ───────────────────────────────────────────────────────────

@cli.command("fetch-positions")
@click.option("--symbol", default="", help="Filter to specific symbol, e.g. US.NVDA")
@click.option(
    "--trd-env",
    default=None,
    type=click.Choice(["REAL", "SIMULATE"], case_sensitive=False),
    help="Override trading environment.",
)
@add_output_options
@click.pass_context
def fetch_positions(
    ctx: click.Context,
    symbol: str,
    trd_env: Optional[str],
    output: str,
    output_path: Optional[str],
) -> None:
    """Fetch current open positions."""
    settings: Settings = ctx.obj["settings"]

    try:
        with TradeContextManager(settings) as tctx:
            svc = AccountService(tctx, settings)
            df = svc.get_positions(symbol=symbol, trd_env=trd_env)

        _handle_output(df, "Positions", output, output_path, settings, "positions")

    except MoomooClientError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(1)


# ── fetch-funds ───────────────────────────────────────────────────────────────

@cli.command("fetch-funds")
@click.option(
    "--trd-env",
    default=None,
    type=click.Choice(["REAL", "SIMULATE"], case_sensitive=False),
    help="Override trading environment.",
)
@add_output_options
@click.pass_context
def fetch_funds(
    ctx: click.Context,
    trd_env: Optional[str],
    output: str,
    output_path: Optional[str],
) -> None:
    """Fetch account balance and buying power."""
    settings: Settings = ctx.obj["settings"]

    try:
        with TradeContextManager(settings) as tctx:
            svc = AccountService(tctx, settings)
            df = svc.get_account_funds(trd_env=trd_env)

        _handle_output(df, "Account Funds", output, output_path, settings, "funds")

    except MoomooClientError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(1)


# ── entrypoint ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
