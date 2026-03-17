"""
Trade context lifecycle management.

``TradeContextManager`` wraps ``moomoo.OpenSecTradeContext`` with the same
open/close/retry pattern as ``QuoteContextManager``.

Important
---------
Order placement requires calling ``unlock_trade`` with the user's password
before any order methods.  This is intentionally NOT done in this module —
it is deferred to a future ``OrderService`` that explicitly manages
the unlock lifecycle.

Usage::

    from moomoo_client.connection.trade_context import TradeContextManager

    with TradeContextManager(settings) as tctx:
        ret, df = tctx.get_acc_list()
        ret, df = tctx.position_list_query(trd_env=ft.TrdEnv.SIMULATE)
"""

import logging
import time
from types import TracebackType
from typing import Optional, Type

import moomoo as ft

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooConnectionError, MoomooRetryExhausted
from moomoo_client.models.enums import SecurityFirm, TradingMarket

log = logging.getLogger(__name__)

_DEFAULT_RETRY_COUNT = 3
_DEFAULT_RETRY_DELAY_S = 2.0


def _resolve_trd_market(market_str: str) -> ft.TrdMarket:
    """Map a config string like ``"US"`` to the moomoo ``TrdMarket`` constant."""
    mapping: dict[str, ft.TrdMarket] = {
        "US": ft.TrdMarket.US,
        "HK": ft.TrdMarket.HK,
        "CN": ft.TrdMarket.CN,
        "SG": ft.TrdMarket.SG,
        "AU": ft.TrdMarket.AU,
        "JP": ft.TrdMarket.JP,
    }
    result = mapping.get(market_str.upper())
    if result is None:
        raise MoomooConnectionError(
            f"Unknown MOOMOO_TRD_MARKET='{market_str}'. "
            f"Valid values: {list(mapping.keys())}"
        )
    return result


def _resolve_security_firm(firm_str: str) -> ft.SecurityFirm:
    """Map a config string like ``"FUTUINC"`` to the moomoo ``SecurityFirm`` constant."""
    mapping: dict[str, ft.SecurityFirm] = {
        "FUTUINC": ft.SecurityFirm.FutuInc,
        "FUTUHK": ft.SecurityFirm.FutuHK,
        "FUTUSG": ft.SecurityFirm.FutuSG,
        "FUTUJP": ft.SecurityFirm.FutuJP,
        "FUTUAU": ft.SecurityFirm.FutuAU,
        "NONE": ft.SecurityFirm.NONE,
    }
    result = mapping.get(firm_str.upper())
    if result is None:
        raise MoomooConnectionError(
            f"Unknown MOOMOO_SECURITY_FIRM='{firm_str}'. "
            f"Valid values: {list(mapping.keys())}"
        )
    return result


class TradeContextManager:
    """
    Context manager for ``moomoo.OpenSecTradeContext``.

    Manages the lifecycle of a trade context for a single market/security-firm
    combination as defined in ``Settings``.

    Parameters
    ----------
    settings : Settings
        Application settings.
    retry_count : int
        Number of open attempts before raising.
    retry_delay_s : float
        Seconds between retry attempts.
    """

    def __init__(
        self,
        settings: Settings,
        retry_count: int = _DEFAULT_RETRY_COUNT,
        retry_delay_s: float = _DEFAULT_RETRY_DELAY_S,
    ) -> None:
        self._settings = settings
        self._retry_count = retry_count
        self._retry_delay_s = retry_delay_s
        self._ctx: Optional[ft.OpenSecTradeContext] = None

    # ── Context manager protocol ──────────────────────────────────────────────

    def __enter__(self) -> ft.OpenSecTradeContext:
        self._ctx = self._open_with_retry()
        return self._ctx

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_val: Optional[BaseException],
        exc_tb: Optional[TracebackType],
    ) -> bool:
        self.close()
        return False

    # ── Public API ────────────────────────────────────────────────────────────

    def close(self) -> None:
        """Close the underlying trade context if it is open."""
        if self._ctx is not None:
            try:
                self._ctx.close()
                log.debug("TradeContext closed.")
            except Exception as exc:
                log.warning("Error closing TradeContext: %s", exc)
            finally:
                self._ctx = None

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _open_with_retry(self) -> ft.OpenSecTradeContext:
        """Open an OpenSecTradeContext with retry logic."""
        trd_market = _resolve_trd_market(self._settings.trd_market)
        security_firm = _resolve_security_firm(self._settings.security_firm)

        last_exc: Optional[Exception] = None

        for attempt in range(1, self._retry_count + 1):
            try:
                log.info(
                    "Opening TradeContext at %s market=%s firm=%s (attempt %d/%d) …",
                    self._settings.opend_address,
                    self._settings.trd_market,
                    self._settings.security_firm,
                    attempt,
                    self._retry_count,
                )
                ctx = ft.OpenSecTradeContext(
                    host=self._settings.host,
                    port=self._settings.port,
                    filter_trdmarket=trd_market,
                    security_firm=security_firm,
                )
                log.info("TradeContext opened successfully.")
                return ctx
            except Exception as exc:
                log.warning(
                    "TradeContext open attempt %d/%d failed: %s",
                    attempt,
                    self._retry_count,
                    exc,
                )
                last_exc = exc
                if attempt < self._retry_count:
                    time.sleep(self._retry_delay_s)

        raise MoomooRetryExhausted(
            f"Failed to open TradeContext at {self._settings.opend_address} "
            f"after {self._retry_count} attempts. Last error: {last_exc}"
        )
