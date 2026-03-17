"""
MarketDataService — historical candles, snapshots, and indicator enrichment.

All methods receive a live ``moomoo.OpenQuoteContext`` (provided by the
caller via ``QuoteContextManager``) and return clean ``pandas.DataFrame``
objects.  No context lifecycle management happens here.

Note on subscriptions
---------------------
The moomoo API enforces per-account subscription quotas.  ``get_market_snapshot``
and real-time methods require active subscriptions.  If you get a
``MoomooSubscriptionError``, check the subscription limits in your moomoo
app or on the OpenD log output.

Note on pagination
------------------
``request_history_kline`` is a paginated API.  A single call may not return
all requested candles.  This service handles pagination automatically by
looping until ``page_req_key`` is ``None``.
"""

import logging
from typing import Optional, Union
from datetime import date, datetime

import numpy as np
import pandas as pd
import talib

import moomoo as ft

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooAPIError, MoomooSubscriptionError, MoomooDataError
from moomoo_client.models.enums import KlineType, AdjustType
from moomoo_client.utils.dataframe_utils import normalize_candles, normalize_snapshot
from moomoo_client.utils.time_utils import to_date_str

log = logging.getLogger(__name__)

# Maximum candles per page for request_history_kline
_MAX_COUNT_PER_PAGE = 1000

# moomoo KLType string → ft.KLType constant
_KLTYPE_MAP: dict[str, ft.KLType] = {
    "K_1M": ft.KLType.K_1M,
    "K_5M": ft.KLType.K_5M,
    "K_15M": ft.KLType.K_15M,
    "K_30M": ft.KLType.K_30M,
    "K_60M": ft.KLType.K_60M,
    "K_DAY": ft.KLType.K_DAY,
    "K_WEEK": ft.KLType.K_WEEK,
    "K_MON": ft.KLType.K_MON,
}

# moomoo AuType string → ft.AuType constant
_AUTYPE_MAP: dict[str, ft.AuType] = {
    "NONE": ft.AuType.NONE,
    "qfq": ft.AuType.QFQ,
    "hfq": ft.AuType.HFQ,
}


class MarketDataService:
    """
    Fetch and enrich market data using an open QuoteContext.

    Parameters
    ----------
    quote_ctx : ft.OpenQuoteContext
        An already-open quote context (provided by ``QuoteContextManager``).
    settings : Settings
        Application settings (used for defaults like output dir).
    """

    def __init__(
        self,
        quote_ctx: ft.OpenQuoteContext,
        settings: Settings,
    ) -> None:
        self._ctx = quote_ctx
        self._settings = settings

    # ── A. Historical candles ─────────────────────────────────────────────────

    def get_history_kline(
        self,
        symbol: str,
        start: Union[str, date, datetime],
        end: Union[str, date, datetime],
        ktype: Union[str, KlineType] = KlineType.K_DAY,
        autype: Union[str, AdjustType] = AdjustType.QFQ,
        max_count: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Fetch historical candles for a single symbol.

        Handles pagination automatically — all pages are concatenated into
        a single DataFrame sorted chronologically.

        Parameters
        ----------
        symbol : str
            moomoo symbol code, e.g. ``"US.NVDA"``.
        start : str | date | datetime
            Start date (inclusive).  Accepts ``"YYYY-MM-DD"`` strings.
        end : str | date | datetime
            End date (inclusive).
        ktype : str | KlineType
            Candle period.  Defaults to ``K_DAY``.
        autype : str | AdjustType
            Price adjustment mode.  Defaults to ``QFQ`` (forward adjusted).
        max_count : int, optional
            Maximum total candles to fetch.  If ``None``, fetches all
            available candles in the requested date range.

        Returns
        -------
        pd.DataFrame
            Columns: symbol, datetime, open, high, low, close, volume,
            turnover, pe_ratio, turnover_rate, change_rate

        Raises
        ------
        MoomooAPIError
            On non-OK return code from the SDK.
        MoomooDataError
            If the returned data cannot be normalized.
        """
        start_str = to_date_str(start)
        end_str = to_date_str(end)

        ktype_val = self._resolve_ktype(ktype)
        autype_val = self._resolve_autype(autype)

        log.info(
            "Fetching history kline: symbol=%s start=%s end=%s ktype=%s autype=%s",
            symbol,
            start_str,
            end_str,
            ktype_val,
            autype_val,
        )

        pages: list[pd.DataFrame] = []
        page_req_key = None
        total_fetched = 0

        while True:
            per_page = _MAX_COUNT_PER_PAGE
            if max_count is not None:
                remaining = max_count - total_fetched
                if remaining <= 0:
                    break
                per_page = min(_MAX_COUNT_PER_PAGE, remaining)

            log.debug(
                "Requesting page: page_req_key=%s max_count=%d",
                page_req_key,
                per_page,
            )

            ret, data, next_page_key = self._ctx.request_history_kline(
                code=symbol,
                start=start_str,
                end=end_str,
                ktype=ktype_val,
                autype=autype_val,
                fields=[ft.KL_FIELD.ALL],
                max_count=per_page,
                page_req_key=page_req_key,
            )

            if ret != ft.RET_OK:
                raise MoomooAPIError(
                    f"request_history_kline failed for {symbol}: {data}",
                    ret_code=ret,
                )

            if data is None or (isinstance(data, pd.DataFrame) and data.empty):
                log.debug("Empty page returned — stopping pagination.")
                break

            pages.append(data)
            total_fetched += len(data)
            log.debug("Fetched page: rows=%d total=%d", len(data), total_fetched)

            page_req_key = next_page_key
            if page_req_key is None:
                break  # no more pages

        if not pages:
            log.warning(
                "No candle data returned for symbol=%s [%s → %s]",
                symbol,
                start_str,
                end_str,
            )
            return pd.DataFrame()

        raw_df = pd.concat(pages, ignore_index=True)
        df = normalize_candles(raw_df, symbol=symbol)
        log.info(
            "History kline fetch complete: symbol=%s rows=%d",
            symbol,
            len(df),
        )
        return df

    # ── B. Market snapshot ────────────────────────────────────────────────────

    def get_market_snapshot(self, symbols: list[str]) -> pd.DataFrame:
        """
        Fetch current quote / snapshot for one or more symbols.

        Note: this method requires the symbols to be subscribed via
        ``subscribe()`` for some account tiers.  If a ``MoomooSubscriptionError``
        is raised, check your subscription quota in OpenD logs.

        Parameters
        ----------
        symbols : list[str]
            List of moomoo symbol codes, e.g. ``["US.NVDA", "US.AAPL"]``.

        Returns
        -------
        pd.DataFrame
            Columns: symbol, update_time, last_price, open_price, high_price,
            low_price, volume, turnover, prev_close_price, change_rate, …

        Raises
        ------
        MoomooSubscriptionError
            If the API returns an error related to missing subscriptions.
        MoomooAPIError
            On other non-OK return codes.
        """
        if not symbols:
            raise ValueError("symbols list must not be empty")

        log.info("Fetching market snapshot for %d symbols: %s", len(symbols), symbols)

        ret, data = self._ctx.get_market_snapshot(symbols)

        if ret != ft.RET_OK:
            err_msg = str(data)
            # Surface subscription errors distinctly
            if "subscribe" in err_msg.lower() or "quota" in err_msg.lower():
                raise MoomooSubscriptionError(
                    f"Snapshot fetch failed — likely a subscription issue. "
                    f"Symbols: {symbols}. API message: {err_msg}",
                    ret_code=ret,
                )
            raise MoomooAPIError(
                f"get_market_snapshot failed: {err_msg}", ret_code=ret
            )

        df = normalize_snapshot(data)
        log.info("Snapshot fetched: %d rows", len(df))
        return df

    # ── C. Real-time scaffolding (structure only, not yet active) ─────────────

    def subscribe(self, symbols: list[str], sub_types: Optional[list] = None) -> None:
        """
        Subscribe to real-time data for the given symbols.

        This method is a scaffold for future streaming support.
        Currently it simply calls the SDK ``subscribe`` method which is
        required for ``get_market_snapshot`` to work on some account tiers.

        Parameters
        ----------
        symbols : list[str]
            Symbols to subscribe.
        sub_types : list, optional
            moomoo subscription type constants (e.g. ``[ft.SubType.QUOTE]``).
            Defaults to ``[ft.SubType.QUOTE]``.
        """
        if sub_types is None:
            sub_types = [ft.SubType.QUOTE]

        log.info("Subscribing to %s for symbols: %s", sub_types, symbols)
        ret, err = self._ctx.subscribe(symbols, sub_types)

        if ret != ft.RET_OK:
            raise MoomooAPIError(
                f"subscribe failed for {symbols}: {err}", ret_code=ret
            )

        log.info("Subscription successful.")

    def unsubscribe(self, symbols: list[str], sub_types: Optional[list] = None) -> None:
        """
        Unsubscribe from real-time data.  Call before closing the context
        if you subscribed during the session.

        Parameters
        ----------
        symbols : list[str]
            Symbols to unsubscribe.
        sub_types : list, optional
            Subscription types to remove.  Defaults to ``[ft.SubType.QUOTE]``.
        """
        if sub_types is None:
            sub_types = [ft.SubType.QUOTE]

        log.debug("Unsubscribing %s from %s", symbols, sub_types)
        ret, err = self._ctx.unsubscribe(symbols, sub_types)

        if ret != ft.RET_OK:
            log.warning("unsubscribe returned non-OK: ret=%d err=%s", ret, err)

    # ── D. Technical indicator enrichment ─────────────────────────────────────

    def enrich_with_indicators(
        self,
        df: pd.DataFrame,
        sma_period: int = 20,
        ema_period: int = 20,
        rsi_period: int = 14,
        atr_period: int = 14,
        macd_fast: int = 12,
        macd_slow: int = 26,
        macd_signal: int = 9,
        bb_period: int = 20,
        bb_std: float = 2.0,
    ) -> pd.DataFrame:
        """
        Enrich a candle DataFrame with standard technical indicators.

        Uses TA-Lib for all calculations.  Requires at least ``max(period)``
        rows in *df* or the leading values will be NaN (this is normal
        TA-Lib behaviour — do not fill them).

        Parameters
        ----------
        df : pd.DataFrame
            Candle DataFrame as returned by ``get_history_kline``.
            Must contain columns: close, high, low, volume.
        sma_period : int
            Simple moving average period.
        ema_period : int
            Exponential moving average period.
        rsi_period : int
            Relative Strength Index period.
        atr_period : int
            Average True Range period.
        macd_fast : int
            MACD fast period.
        macd_slow : int
            MACD slow period.
        macd_signal : int
            MACD signal period.
        bb_period : int
            Bollinger Band period.
        bb_std : float
            Bollinger Band standard deviation multiplier.

        Returns
        -------
        pd.DataFrame
            Original DataFrame with additional indicator columns appended.
            Modifies a copy — does not mutate the input.

        Raises
        ------
        MoomooDataError
            If required columns are missing.
        """
        required = {"close", "high", "low", "volume"}
        missing = required - set(df.columns)
        if missing:
            raise MoomooDataError(
                f"Cannot compute indicators — missing columns: {missing}. "
                f"Ensure you pass a DataFrame from get_history_kline()."
            )

        df = df.copy()

        close = df["close"].to_numpy(dtype=float)
        high = df["high"].to_numpy(dtype=float)
        low = df["low"].to_numpy(dtype=float)

        # SMA
        df[f"sma_{sma_period}"] = talib.SMA(close, timeperiod=sma_period)

        # EMA
        df[f"ema_{ema_period}"] = talib.EMA(close, timeperiod=ema_period)

        # RSI
        df[f"rsi_{rsi_period}"] = talib.RSI(close, timeperiod=rsi_period)

        # ATR
        df[f"atr_{atr_period}"] = talib.ATR(high, low, close, timeperiod=atr_period)

        # MACD
        macd, macd_sig, macd_hist = talib.MACD(
            close,
            fastperiod=macd_fast,
            slowperiod=macd_slow,
            signalperiod=macd_signal,
        )
        df["macd"] = macd
        df["macd_signal"] = macd_sig
        df["macd_hist"] = macd_hist

        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = talib.BBANDS(
            close,
            timeperiod=bb_period,
            nbdevup=bb_std,
            nbdevdn=bb_std,
            matype=0,  # simple MA
        )
        df["bb_upper"] = bb_upper
        df["bb_middle"] = bb_middle
        df["bb_lower"] = bb_lower

        log.debug(
            "Indicators enriched: sma%d ema%d rsi%d atr%d macd(%d,%d,%d) bb(%d,%.1f)",
            sma_period,
            ema_period,
            rsi_period,
            atr_period,
            macd_fast,
            macd_slow,
            macd_signal,
            bb_period,
            bb_std,
        )
        return df

    # ── Private helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _resolve_ktype(ktype: Union[str, KlineType]) -> ft.KLType:
        """Convert a ktype string or enum to the moomoo SDK KLType constant."""
        key = ktype.value if isinstance(ktype, KlineType) else str(ktype).upper()
        result = _KLTYPE_MAP.get(key)
        if result is None:
            raise ValueError(
                f"Unknown ktype='{ktype}'. Valid values: {list(_KLTYPE_MAP.keys())}"
            )
        return result

    @staticmethod
    def _resolve_autype(autype: Union[str, AdjustType]) -> ft.AuType:
        """Convert an autype string or enum to the moomoo SDK AuType constant."""
        key = autype.value if isinstance(autype, AdjustType) else str(autype)
        result = _AUTYPE_MAP.get(key)
        if result is None:
            raise ValueError(
                f"Unknown autype='{autype}'. Valid values: {list(_AUTYPE_MAP.keys())}"
            )
        return result
