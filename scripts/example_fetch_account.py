"""
Example: fetch account list, funds, and positions.

Run from the project root:
    python scripts/example_fetch_account.py

Requires OpenD to be running and .env to be configured.
By default uses SIMULATE environment — change MOOMOO_TRD_ENV in .env
or in the Settings.from_env() call below for live account data.
"""

import sys
from pathlib import Path

# Allow running from the project root without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from moomoo_client.config import Settings
from moomoo_client.logging_config import configure_logging
from moomoo_client.connection.trade_context import TradeContextManager
from moomoo_client.services.account_service import AccountService
from moomoo_client.utils.io_utils import save_dataframe
from moomoo_client.exceptions import MoomooClientError


def _section(title: str) -> None:
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"{'─' * 60}")


def main() -> None:
    settings = Settings.from_env()
    configure_logging(level=settings.log_level)
    settings.ensure_output_dir()

    print(f"\n{'═' * 60}")
    print(f"  Account data fetch — env={settings.trd_env}")
    print(f"{'═' * 60}")

    try:
        with TradeContextManager(settings) as tctx:
            svc = AccountService(tctx, settings)

            # A. Account list
            _section("Account List")
            accounts_df = svc.get_account_list()
            if accounts_df.empty:
                print("  No accounts found.")
            else:
                print(accounts_df.to_string(index=False))

            # B. Account funds
            _section(f"Account Funds ({settings.trd_env})")
            funds_df = svc.get_account_funds()
            if funds_df.empty:
                print("  No fund data returned.")
            else:
                # Transpose for readability
                print(funds_df.T.to_string(header=False))

            # C. Positions
            _section(f"Open Positions ({settings.trd_env})")
            positions_df = svc.get_positions()
            if positions_df.empty:
                print("  No open positions.")
            else:
                print(positions_df.to_string(index=False))

        # Save positions to CSV
        if not positions_df.empty:
            out_path = save_dataframe(
                positions_df,
                settings.output_dir,
                filename="positions",
                fmt="csv",
            )
            print(f"\nPositions saved → {out_path}")

        if not funds_df.empty:
            out_path = save_dataframe(
                funds_df,
                settings.output_dir,
                filename="funds",
                fmt="csv",
            )
            print(f"Funds saved → {out_path}")

    except MoomooClientError as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
