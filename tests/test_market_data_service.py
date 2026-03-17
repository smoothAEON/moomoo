"""
Tests for MarketDataService.

The moomoo SDK is mocked throughout — no live connection required.
"""

import sys
from pathlib import Path
import os

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import pandas as pd
import numpy as np
from unittest.mock import MagicMock, patch, PropertyMock

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooAPIError, MoomooDataError


# ── Fixtures ─────────────────────────────────────────────────────────────────

def _make_settings() -> Settings:
    """Create a minimal Settings instance without touching env vars."""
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


def _raw_candle_df() -> pd.DataFrame:
    """Minimal raw candle DataFrame as returned by the moomoo SDK."""
    return pd.DataFrame({
        "code": ["US.NVDA"] * 5,
        "time_key": [
            "2025-01-02 00:00:00",
            "2025-01-03 00:00:00",
            "2025-01-06 00:00:00",
            "2025-01-07 00:00:00",
            "2025-01-08 00:00:00",
        ],
        "open":   [130.0, 132.0, 131.0, 133.0, 135.0],
        "high":   [133.0, 134.0, 133.5, 136.0, 137.0],
        "low":    [129.0, 130.0, 130.0, 131.0, 134.0],
        "close":  [132.0, 131.5, 133.0, 135.0, 136.5],
        "volume": [1_000_000, 1_100_000, 950_000, 1_200_000, 1_050_000],
        "turnover": [1.32e8, 1.45e8, 1.26e8, 1.62e8, 1.43e8],
        "pe_ratio": [50.0] * 5,
        "turnover_rate": [0.002] * 5,
        "change_rate": [0.015, -0.004, 0.011, 0.015, 0.011],
    })


# ── Tests: get_history_kline ─────────────────────────────────────────────────

class TestGetHistoryKline:

    def _mock_ctx(self, raw_df: pd.DataFrame):
        """Return a mock QuoteContext that yields one page of raw_df."""
        ctx = MagicMock()
        # First call returns data; second call (if pagination loop continues)
        # returns empty to terminate the loop.
        ctx.request_history_kline.side_effect = [
            (0, raw_df, None),  # ret=RET_OK, data, page_req_key=None (no more pages)
        ]
        return ctx

    def test_returns_dataframe(self):
        """get_history_kline returns a non-empty DataFrame on success."""
        import moomoo as ft
        settings = _make_settings()
        raw_df = _raw_candle_df()
        ctx = self._mock_ctx(raw_df)

        # Patch ft.RET_OK to be 0 (the real value)
        with patch("moomoo_client.services.market_data_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.KLType.K_DAY = "K_DAY"
            mock_ft.AuType.QFQ = "qfq"
            mock_ft.AuType.NONE = "NONE"
            mock_ft.AuType.HFQ = "hfq"
            mock_ft.KL_FIELD.ALL = None
            mock_ft.KLType.K_1M = "K_1M"
            mock_ft.KLType.K_5M = "K_5M"
            mock_ft.KLType.K_15M = "K_15M"
            mock_ft.KLType.K_30M = "K_30M"
            mock_ft.KLType.K_60M = "K_60M"
            mock_ft.KLType.K_WEEK = "K_WEEK"
            mock_ft.KLType.K_MON = "K_MON"

            from moomoo_client.services.market_data_service import MarketDataService
            svc = MarketDataService(ctx, settings)
            df = svc.get_history_kline("US.NVDA", "2025-01-01", "2025-01-31")

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 5
        assert "symbol" in df.columns
        assert "datetime" in df.columns
        assert "close" in df.columns

    def test_api_error_raises(self):
        """Non-OK return code raises MoomooAPIError."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.request_history_kline.return_value = (1, "some error", None)

        with patch("moomoo_client.services.market_data_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.KLType.K_DAY = "K_DAY"
            mock_ft.AuType.QFQ = "qfq"
            mock_ft.AuType.NONE = "NONE"
            mock_ft.AuType.HFQ = "hfq"
            mock_ft.KL_FIELD.ALL = None
            mock_ft.KLType.K_1M = mock_ft.KLType.K_5M = mock_ft.KLType.K_15M = None
            mock_ft.KLType.K_30M = mock_ft.KLType.K_60M = None
            mock_ft.KLType.K_WEEK = mock_ft.KLType.K_MON = None

            from importlib import reload
            import moomoo_client.services.market_data_service as svc_module
            reload(svc_module)

            from moomoo_client.services.market_data_service import MarketDataService
            svc = MarketDataService(ctx, settings)
            with pytest.raises(MoomooAPIError):
                svc.get_history_kline("US.NVDA", "2025-01-01", "2025-01-31")

    def test_empty_response_returns_empty_df(self):
        """Empty API response returns an empty DataFrame, not an error."""
        settings = _make_settings()
        ctx = MagicMock()
        ctx.request_history_kline.return_value = (0, pd.DataFrame(), None)

        with patch("moomoo_client.services.market_data_service.ft") as mock_ft:
            mock_ft.RET_OK = 0
            mock_ft.KLType.K_DAY = "K_DAY"
            mock_ft.AuType.QFQ = "qfq"
            mock_ft.AuType.NONE = "NONE"
            mock_ft.AuType.HFQ = "hfq"
            mock_ft.KL_FIELD.ALL = None
            mock_ft.KLType.K_1M = mock_ft.KLType.K_5M = None
            mock_ft.KLType.K_15M = mock_ft.KLType.K_30M = None
            mock_ft.KLType.K_60M = mock_ft.KLType.K_WEEK = None
            mock_ft.KLType.K_MON = None

            from moomoo_client.services.market_data_service import MarketDataService
            svc = MarketDataService(ctx, settings)
            df = svc.get_history_kline("US.NVDA", "2025-01-01", "2025-01-31")

        assert isinstance(df, pd.DataFrame)
        assert df.empty


# ── Tests: enrich_with_indicators ────────────────────────────────────────────

class TestEnrichWithIndicators:
    """Indicator enrichment uses TA-Lib and returns expected columns."""

    def _make_long_df(self, n: int = 60) -> pd.DataFrame:
        """Create a synthetic candle DataFrame long enough for all indicators."""
        np.random.seed(42)
        close = 100 + np.cumsum(np.random.randn(n) * 0.5)
        return pd.DataFrame({
            "symbol": ["US.NVDA"] * n,
            "datetime": pd.date_range("2025-01-01", periods=n, freq="D", tz="UTC"),
            "open": close * 0.99,
            "high": close * 1.01,
            "low": close * 0.98,
            "close": close,
            "volume": np.random.randint(1_000_000, 2_000_000, n),
            "turnover": close * np.random.randint(1_000_000, 2_000_000, n),
            "pe_ratio": np.nan,
            "turnover_rate": np.nan,
            "change_rate": np.nan,
        })

    def test_indicator_columns_present(self):
        """All expected indicator columns are appended."""
        settings = _make_settings()
        ctx = MagicMock()

        with patch("moomoo_client.services.market_data_service.ft"):
            from moomoo_client.services.market_data_service import MarketDataService
            svc = MarketDataService(ctx, settings)

        df = self._make_long_df(60)
        result = svc.enrich_with_indicators(df)

        expected_cols = [
            "sma_20", "ema_20", "rsi_14", "atr_14",
            "macd", "macd_signal", "macd_hist",
            "bb_upper", "bb_middle", "bb_lower",
        ]
        for col in expected_cols:
            assert col in result.columns, f"Missing indicator column: {col}"

    def test_does_not_mutate_input(self):
        """enrich_with_indicators returns a copy; input is unchanged."""
        settings = _make_settings()
        ctx = MagicMock()

        with patch("moomoo_client.services.market_data_service.ft"):
            from moomoo_client.services.market_data_service import MarketDataService
            svc = MarketDataService(ctx, settings)

        df = self._make_long_df(60)
        original_cols = list(df.columns)
        _ = svc.enrich_with_indicators(df)
        assert list(df.columns) == original_cols

    def test_missing_columns_raises(self):
        """Missing required columns raise MoomooDataError."""
        settings = _make_settings()
        ctx = MagicMock()

        with patch("moomoo_client.services.market_data_service.ft"):
            from moomoo_client.services.market_data_service import MarketDataService
            svc = MarketDataService(ctx, settings)

        bad_df = pd.DataFrame({"symbol": ["US.NVDA"], "close": [100.0]})
        with pytest.raises(MoomooDataError, match="missing columns"):
            svc.enrich_with_indicators(bad_df)
