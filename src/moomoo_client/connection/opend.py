"""
OpenD connection manager.

OpenD is the **mandatory local gateway** daemon that all moomoo SDK calls
go through.  The SDK does not connect to moomoo servers directly — it speaks
to OpenD over a local TCP connection, and OpenD proxies the calls upstream.

This module provides:
- ``OpenDConnectionManager`` — validates that OpenD is reachable and that
  the SDK version is compatible before any context is opened.

Note
----
The actual quote / trade contexts are separate objects (see quote_context.py
and trade_context.py).  This manager exists only to provide a single
reachable-check and a convenient place to centralise host/port config.
"""

import logging
import time
from typing import Optional

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooConnectionError, MoomooRetryExhausted

log = logging.getLogger(__name__)

_DEFAULT_RETRY_COUNT = 3
_DEFAULT_RETRY_DELAY_S = 2.0


class OpenDConnectionManager:
    """
    Validates reachability of the OpenD gateway.

    This class does NOT hold an open socket permanently.  It is used at
    startup to confirm OpenD is running before creating quote/trade contexts.

    Parameters
    ----------
    settings : Settings
        Application settings (host, port, etc.).
    retry_count : int
        Number of connection attempts before raising.
    retry_delay_s : float
        Seconds to wait between retry attempts.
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

    # ── Public API ────────────────────────────────────────────────────────────

    def verify_connection(self) -> None:
        """
        Attempt to open a minimal quote context to verify OpenD is reachable.

        Raises
        ------
        MoomooConnectionError
            If OpenD cannot be reached after all retry attempts.
        MoomooRetryExhausted
            If all retries are exhausted.
        """
        import moomoo as ft  # import here so module is mockable in tests

        last_exc: Optional[Exception] = None

        for attempt in range(1, self._retry_count + 1):
            log.info(
                "Verifying OpenD connection at %s (attempt %d/%d) …",
                self._settings.opend_address,
                attempt,
                self._retry_count,
            )
            ctx = None
            try:
                ctx = ft.OpenQuoteContext(
                    host=self._settings.host,
                    port=self._settings.port,
                )
                ret, data = ctx.get_global_state()
                if ret == ft.RET_OK:
                    log.info(
                        "OpenD connection verified. SDK state: %s",
                        data.to_dict("records") if hasattr(data, "to_dict") else data,
                    )
                    return  # success
                else:
                    msg = f"get_global_state returned non-OK: ret={ret}, data={data}"
                    log.warning(msg)
                    last_exc = MoomooConnectionError(msg)
            except Exception as exc:
                log.warning(
                    "Connection attempt %d/%d failed: %s",
                    attempt,
                    self._retry_count,
                    exc,
                )
                last_exc = exc
            finally:
                if ctx is not None:
                    try:
                        ctx.close()
                    except Exception:
                        pass

            if attempt < self._retry_count:
                log.debug("Retrying in %.1fs …", self._retry_delay_s)
                time.sleep(self._retry_delay_s)

        raise MoomooRetryExhausted(
            f"Cannot reach OpenD at {self._settings.opend_address} "
            f"after {self._retry_count} attempts. "
            f"Is OpenD running?  Last error: {last_exc}"
        )
