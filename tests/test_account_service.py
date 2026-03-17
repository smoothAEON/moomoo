"""
Tests for AccountService.

The moomoo SDK is mocked throughout — no live connection required.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import pandas as pd
from unittest.mock import MagicMock, patch

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooAPIError


# ── Fixtures ─────────────────────────────────────────────────────────────────

def _make_settings() -> Settings:
    return Settings(
        host="127.0.0.1",
        port=11111,
        trd_market="US",
        security_firm="FUTUINC",
        trd_env="SIMULATE",
        password_unlock="",
        default_symbols=["US.NVDA"],
        output_dir=Path("data"),
        log_level="WARNING",
    )


def _raw_accounts_df() -> pd.DataFrame:
    return pd.DataFrame({
        "acc_id": [123456789],
        "trd_env": ["SIMULATE"],
        "acc_type": ["MARGIN"],
        "card_num": ["****1234"],
        "security_firm": ["FutuInc"],
        "trd_market_auth": ["US"],
    })


def _raw_funds_df() -> pd.DataFrame:
    return pd.DataFrame({
        "power": [100_000.0],
        "max_power_short": [0.0],
        "net_cash_power": [50_000.0],
        "long_power": [100_000.0],
        "short_power": [0.0],
        "total_assets": [150_000.0],
        "cash": [50_000.0],
        "market_val": [100_000.0],
        "unrealized_pl": [2_500.0],
        "realized_pl": [1_000.0],
        "frozen_cash": [0.0],
        "avl_withdrawal_cash": [45_000.0],
    })


def _raw_positions_df() -> pd.DataFrame:
    return pd.DataFrame({
        "code": ["US.NVDA"],
        "stock_name": ["NVIDIA Corp"],
        "qty": [100.0],
        "can_sell_qty": [100.0],
        "cost_price": [120.0],
        "cost_price_valid": [True],
        "market_val": [13_500.0],
        "nominal_price": [135.0],
        "unrealized_pl": [1_500.0],
        "unrealized_pl_ratio": [0.125],
        "realized_pl": [0.0],
        "pl_ratio": [0.125],
        "pl_val": [1_500.0],
        "today_buy_qty": [0.0],
        "today_buy_val": [0.0],
        "today_sell_qty": [0.0],
        "today_sell_val": [0.0],
        "position_side": ["LONG"],
    })


# ── Tests: get_account_list ───────────────────────────────────────────────────

class TestGetAccountList:

    def test_returns_dataframe(self):
        """get_account_list returns a DataFrame with account rows."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.get_acc_list.return_value = (0, _raw_accounts_df())

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            df = svc.get_account_list()

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 1
        assert "acc_id" in df.columns

    def test_api_error_raises(self):
        """Non-OK return code raises MoomooAPIError."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.get_acc_list.return_value = (1, "Permission denied")

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            with pytest.raises(MoomooAPIError):
                svc.get_account_list()


# ── Tests: get_account_funds ─────────────────────────────────────────────────

class TestGetAccountFunds:

    def test_returns_dataframe(self):
        """get_account_funds returns a DataFrame with fund data."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.accinfo_query.return_value = (0, _raw_funds_df())

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            df = svc.get_account_funds()

        assert isinstance(df, pd.DataFrame)
        assert "cash" in df.columns
        assert "total_assets" in df.columns
        assert df["cash"].iloc[0] == 50_000.0

    def test_api_error_raises(self):
        """Non-OK return code raises MoomooAPIError."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.accinfo_query.return_value = (1, "error")

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            with pytest.raises(MoomooAPIError):
                svc.get_account_funds()


# ── Tests: get_positions ──────────────────────────────────────────────────────

class TestGetPositions:

    def test_returns_dataframe_with_positions(self):
        """get_positions returns a DataFrame with position rows."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.position_list_query.return_value = (0, _raw_positions_df())

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            df = svc.get_positions()

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 1
        assert df["code"].iloc[0] == "US.NVDA"
        assert df["qty"].iloc[0] == 100.0
        assert df["unrealized_pl"].iloc[0] == 1_500.0

    def test_empty_positions_returns_empty_df(self):
        """No open positions returns an empty DataFrame (not an error)."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.position_list_query.return_value = (0, pd.DataFrame())

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            df = svc.get_positions()

        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_api_error_raises(self):
        """Non-OK return code raises MoomooAPIError."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.position_list_query.return_value = (1, "error")

        with patch("moomoo_client.services.account_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.TrdEnv.SIMULATE = "SIMULATE"
            mock_ft.TrdEnv.REAL = "REAL"
            mock_ft.Currency.USD = "USD"

            from moomoo_client.services.account_service import AccountService
            svc = AccountService(ctx, settings)
            with pytest.raises(MoomooAPIError):
                svc.get_positions()
