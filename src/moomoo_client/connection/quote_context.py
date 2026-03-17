"""
Quote context lifecycle management.

``QuoteContextManager`` wraps ``moomoo.OpenQuoteContext`` with:
- automatic open on enter
- guaranteed close on exit (even on exception)
- a simple retry loop for transient connection failures
- a ``get()`` accessor that services use to make SDK calls

Usage::

    with QuoteContextManager(settings) as qctx:
        ret, df = qctx.get_market_snapshot(["US.NVDA"])

The context object exposed by ``__enter__`` is the raw
``moomoo.OpenQuoteContext`` instance, so all SDK methods are available
on it directly.
"""

import logging
import time
from types import TracebackType
from typing import Optional, Type

import moomoo as ft

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooConnectionError, MoomooRetryExhausted

log = logging.getLogger(__name__)

_DEFAULT_RETRY_COUNT = 3
_DEFAULT_RETRY_DELAY_S = 2.0


class QuoteContextManager:
    """
    Context manager for ``moomoo.OpenQuoteContext``.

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
        self._ctx: Optional[ft.OpenQuoteContext] = None

    # ── Context manager protocol ──────────────────────────────────────────────

    def __enter__(self) -> ft.OpenQuoteContext:
        self._ctx = self._open_with_retry()
        return self._ctx

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc_val: Optional[BaseException],
        exc_tb: Optional[TracebackType],
    ) -> bool:
        self.close()
        return False  # do not suppress exceptions

    # ── Public API ────────────────────────────────────────────────────────────

    def close(self) -> None:
        """Close the underlying quote context if it is open."""
        if self._ctx is not None:
            try:
                self._ctx.close()
                log.debug("QuoteContext closed.")
            except Exception as exc:
                log.warning("Error closing QuoteContext: %s", exc)
            finally:
                self._ctx = None

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _open_with_retry(self) -> ft.OpenQuoteContext:
        """Open an OpenQuoteContext with retry logic."""
        last_exc: Optional[Exception] = None

        for attempt in range(1, self._retry_count + 1):
            try:
                log.info(
                    "Opening QuoteContext at %s (attempt %d/%d) …",
                    self._settings.opend_address,
                    attempt,
                    self._retry_count,
                )
                ctx = ft.OpenQuoteContext(
                    host=self._settings.host,
                    port=self._settings.port,
                )
                log.info("QuoteContext opened successfully.")
                return ctx
            except Exception as exc:
                log.warning(
                    "QuoteContext open attempt %d/%d failed: %s",
                    attempt,
                    self._retry_count,
                    exc,
                )
                last_exc = exc
                if attempt < self._retry_count:
                    time.sleep(self._retry_delay_s)

        raise MoomooRetryExhausted(
            f"Failed to open QuoteContext at {self._settings.opend_address} "
            f"after {self._retry_count} attempts. Last error: {last_exc}"
        )
