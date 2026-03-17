"""
Tests for moomoo_client.config.Settings.
"""

import os
import pytest
from unittest.mock import patch

# Ensure src is importable
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooConfigError


class TestSettingsFromEnv:
    """Settings.from_env() parses environment variables correctly."""

    def _make_env(self, overrides: dict | None = None) -> dict:
        base = {
            "MOOMOO_HOST": "127.0.0.1",
            "MOOMOO_PORT": "11111",
            "MOOMOO_TRD_MARKET": "US",
            "MOOMOO_SECURITY_FIRM": "FUTUINC",
            "MOOMOO_TRD_ENV": "SIMULATE",
            "MOOMOO_PASSWORD_UNLOCK": "",
            "MOOMOO_DEFAULT_SYMBOLS": "US.NVDA,US.AAPL",
            "MOOMOO_OUTPUT_DIR": "data",
            "MOOMOO_LOG_LEVEL": "INFO",
        }
        if overrides:
            base.update(overrides)
        return base

    def test_defaults_load(self, tmp_path):
        """All expected fields are populated from env vars."""
        env = self._make_env()
        with patch.dict(os.environ, env, clear=True):
            s = Settings.from_env()

        assert s.host == "127.0.0.1"
        assert s.port == 11111
        assert s.trd_market == "US"
        assert s.security_firm == "FUTUINC"
        assert s.trd_env == "SIMULATE"
        assert s.default_symbols == ["US.NVDA", "US.AAPL"]
        assert s.log_level == "INFO"

    def test_port_must_be_integer(self):
        """Non-integer MOOMOO_PORT raises MoomooConfigError."""
        env = self._make_env({"MOOMOO_PORT": "not_a_port"})
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(MoomooConfigError, match="MOOMOO_PORT must be an integer"):
                Settings.from_env()

    def test_trd_market_uppercased(self):
        """MOOMOO_TRD_MARKET is uppercased regardless of input."""
        env = self._make_env({"MOOMOO_TRD_MARKET": "us"})
        with patch.dict(os.environ, env, clear=True):
            s = Settings.from_env()
        assert s.trd_market == "US"

    def test_trd_env_uppercased(self):
        """MOOMOO_TRD_ENV is uppercased regardless of input."""
        env = self._make_env({"MOOMOO_TRD_ENV": "real"})
        with patch.dict(os.environ, env, clear=True):
            s = Settings.from_env()
        assert s.trd_env == "REAL"

    def test_symbols_parsed_from_comma_list(self):
        """Default symbols are split on commas and stripped."""
        env = self._make_env({"MOOMOO_DEFAULT_SYMBOLS": " US.NVDA , US.AAPL , US.MSFT "})
        with patch.dict(os.environ, env, clear=True):
            s = Settings.from_env()
        assert s.default_symbols == ["US.NVDA", "US.AAPL", "US.MSFT"]

    def test_opend_address_property(self):
        """opend_address property returns host:port string."""
        env = self._make_env({"MOOMOO_HOST": "192.168.1.10", "MOOMOO_PORT": "22222"})
        with patch.dict(os.environ, env, clear=True):
            s = Settings.from_env()
        assert s.opend_address == "192.168.1.10:22222"

    def test_ensure_output_dir_creates_path(self, tmp_path):
        """ensure_output_dir creates the directory if it doesn't exist."""
        out_dir = tmp_path / "test_output"
        env = self._make_env({"MOOMOO_OUTPUT_DIR": str(out_dir)})
        with patch.dict(os.environ, env, clear=True):
            s = Settings.from_env()
        assert not out_dir.exists()
        s.ensure_output_dir()
        assert out_dir.exists()
