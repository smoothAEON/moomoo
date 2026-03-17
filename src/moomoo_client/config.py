"""
Typed configuration layer for moomoo_client.

All configuration is read from environment variables (or a .env file).
No hardcoded defaults for credentials or host addresses beyond localhost.

Usage::

    from moomoo_client.config import Settings
    settings = Settings.from_env()
"""

import os
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from moomoo_client.exceptions import MoomooConfigError

log = logging.getLogger(__name__)


def _require_env(key: str) -> str:
    """Read a required env var or raise MoomooConfigError."""
    val = os.getenv(key)
    if not val:
        raise MoomooConfigError(
            f"Required environment variable '{key}' is not set. "
            f"Copy .env.example to .env and fill in your values."
        )
    return val


def _optional_env(key: str, default: str = "") -> str:
    """Read an optional env var, returning *default* if absent."""
    return os.getenv(key, default)


@dataclass(frozen=True)
class Settings:
    """
    Immutable, typed settings object populated from environment variables.

    Attributes
    ----------
    host : str
        OpenD gateway host address.
    port : int
        OpenD gateway port.
    trd_market : str
        Default trading market (e.g. ``"US"``, ``"HK"``).
    security_firm : str
        Security firm identifier (e.g. ``"FUTUINC"``).
    trd_env : str
        Trading environment: ``"REAL"`` or ``"SIMULATE"``.
    password_unlock : str
        Trade unlock password — empty string if not set.
        Do NOT use for order placement until explicitly unlocking.
    default_symbols : list[str]
        Default symbol list for CLI commands that omit ``--symbols``.
    output_dir : Path
        Root directory for saved data files.
    log_level : str
        Logging level string.
    """

    host: str
    port: int
    trd_market: str
    security_firm: str
    trd_env: str
    password_unlock: str
    default_symbols: list[str]
    output_dir: Path
    log_level: str

    # ── factories ─────────────────────────────────────────────────────────────

    @classmethod
    def from_env(cls, env_file: Optional[str] = None) -> "Settings":
        """
        Build a Settings instance from environment variables.

        Loads a ``.env`` file if one exists at *env_file* (defaults to
        ``.env`` in the current working directory).

        Parameters
        ----------
        env_file : str, optional
            Explicit path to a ``.env`` file.  If omitted, ``python-dotenv``
            searches upward from the working directory.
        """
        load_dotenv(dotenv_path=env_file, override=False)
        log.debug("Loaded .env from: %s", env_file or "auto-detected")

        host = _optional_env("MOOMOO_HOST", "127.0.0.1")

        port_raw = _optional_env("MOOMOO_PORT", "11111")
        try:
            port = int(port_raw)
        except ValueError as exc:
            raise MoomooConfigError(
                f"MOOMOO_PORT must be an integer, got: '{port_raw}'"
            ) from exc

        trd_market = _optional_env("MOOMOO_TRD_MARKET", "US").upper()
        security_firm = _optional_env("MOOMOO_SECURITY_FIRM", "FUTUINC").upper()
        trd_env = _optional_env("MOOMOO_TRD_ENV", "SIMULATE").upper()
        password_unlock = _optional_env("MOOMOO_PASSWORD_UNLOCK", "")

        symbols_raw = _optional_env(
            "MOOMOO_DEFAULT_SYMBOLS", "US.NVDA,US.AAPL,US.MSFT"
        )
        default_symbols = [s.strip() for s in symbols_raw.split(",") if s.strip()]

        output_dir = Path(_optional_env("MOOMOO_OUTPUT_DIR", "data"))
        log_level = _optional_env("MOOMOO_LOG_LEVEL", "INFO").upper()

        instance = cls(
            host=host,
            port=port,
            trd_market=trd_market,
            security_firm=security_firm,
            trd_env=trd_env,
            password_unlock=password_unlock,
            default_symbols=default_symbols,
            output_dir=output_dir,
            log_level=log_level,
        )
        log.info(
            "Settings loaded: host=%s port=%d trd_market=%s trd_env=%s output_dir=%s",
            instance.host,
            instance.port,
            instance.trd_market,
            instance.trd_env,
            instance.output_dir,
        )
        return instance

    # ── helpers ───────────────────────────────────────────────────────────────

    def ensure_output_dir(self) -> Path:
        """Create output_dir (and parents) if it does not exist, then return it."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        return self.output_dir

    @property
    def opend_address(self) -> str:
        """Return human-readable ``host:port`` string for log messages."""
        return f"{self.host}:{self.port}"
