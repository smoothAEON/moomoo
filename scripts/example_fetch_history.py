"""
Example: fetch daily candles for NVDA and enrich with technical indicators.

Run from the project root:
    python scripts/example_fetch_history.py

Requires OpenD to be running and .env to be configured.
"""

import sys
from pathlib import Path

# Allow running from the project root without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from moomoo_client.config import Settings
from moomoo_client.logging_config import configure_logging
from moomoo_client.connection.quote_context import QuoteContextManager
from moomoo_client.services.market_data_service import MarketDataService
from moomoo_client.utils.io_utils import save_dataframe
from moomoo_client.exceptions import MoomooClientError


def main() -> None:
    settings = Settings.from_env()
    configure_logging(level=settings.log_level)
    settings.ensure_output_dir()

    symbol = "US.NVDA"
    start = "2025-01-01"
    end = "2025-03-01"
    ktype = "K_DAY"

    print(f"\n{'═' * 60}")
    print(f"  Fetching {ktype} candles for {symbol}")
    print(f"  Period: {start} → {end}")
    print(f"{'═' * 60}\n")

    try:
        with QuoteContextManager(settings) as qctx:
            svc = MarketDataService(qctx, settings)

            # Fetch raw candles
            df = svc.get_history_kline(
                symbol=symbol,
                start=start,
                end=end,
                ktype=ktype,
                autype="qfq",
            )

            print(f"Raw candles — {len(df)} rows")
            print(df.head(5).to_string(index=False))
            print()

            # Enrich with indicators
            df_enriched = svc.enrich_with_indicators(df)

            print(f"Enriched candles — columns: {list(df_enriched.columns)}")
            print(df_enriched.tail(5).to_string(index=False))
            print()

        # Save to disk
        out_path = save_dataframe(
            df_enriched,
            settings.output_dir,
            filename=f"nvda_daily_enriched",
            fmt="csv",
        )
        print(f"Saved → {out_path}")

    except MoomooClientError as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
