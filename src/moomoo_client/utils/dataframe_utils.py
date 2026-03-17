"""
DataFrame normalization helpers for moomoo_client.

These functions accept a raw DataFrame as returned by the moomoo SDK and
return a clean, consistently typed DataFrame.  No SDK imports here —
the functions are pure pandas transformations.
"""

import logging
from typing import Optional

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


# ── Column name mappings ──────────────────────────────────────────────────────

# moomoo SDK candle column names → our canonical names
_CANDLE_RENAME: dict[str, str] = {
    "code": "symbol",
    "time_key": "datetime",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "volume": "volume",
    "turnover": "turnover",
    "pe_ratio": "pe_ratio",
    "turnover_rate": "turnover_rate",
    "change_rate": "change_rate",
    "last_valid_time": "last_valid_time",
}

# moomoo SDK snapshot column names → our canonical names
_SNAPSHOT_RENAME: dict[str, str] = {
    "code": "symbol",
    "update_time": "update_time",
    "last_price": "last_price",
    "open_price": "open_price",
    "high_price": "high_price",
    "low_price": "low_price",
    "volume": "volume",
    "turnover": "turnover",
    "prev_close_price": "prev_close_price",
    "change_rate": "change_rate",
    "amplitude": "amplitude",
    "suspension": "suspension",
}

_POSITION_RENAME: dict[str, str] = {
    "code": "code",
    "stock_name": "stock_name",
    "qty": "qty",
    "can_sell_qty": "can_sell_qty",
    "cost_price": "cost_price",
    "cost_price_valid": "cost_price_valid",
    "market_val": "market_val",
    "nominal_price": "nominal_price",
    "unrealized_pl": "unrealized_pl",
    "unrealized_pl_ratio": "unrealized_pl_ratio",
    "realized_pl": "realized_pl",
    "pl_ratio": "pl_ratio",
    "pl_val": "pl_val",
    "today_buy_qty": "today_buy_qty",
    "today_buy_val": "today_buy_val",
    "today_sell_qty": "today_sell_qty",
    "today_sell_val": "today_sell_val",
    "position_side": "position_side",
}


def normalize_candles(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    """
    Normalize a raw candle DataFrame returned by ``request_history_kline``.

    - Renames columns to canonical names
    - Ensures ``symbol`` column is present
    - Parses ``datetime`` to pandas Timestamp (UTC)
    - Casts numeric columns to appropriate dtypes
    - Sorts chronologically
    - Resets index

    Parameters
    ----------
    df : pd.DataFrame
        Raw DataFrame from the moomoo SDK.
    symbol : str
        Symbol code (e.g. ``"US.NVDA"``) — used to populate the column
        if it isn't already present.

    Returns
    -------
    pd.DataFrame
    """
    if df is None or df.empty:
        log.warning("normalize_candles received empty DataFrame for symbol=%s", symbol)
        return pd.DataFrame()

    # Rename only the columns that exist to avoid KeyError
    rename_map = {k: v for k, v in _CANDLE_RENAME.items() if k in df.columns}
    df = df.rename(columns=rename_map).copy()

    # Ensure symbol column
    if "symbol" not in df.columns:
        df["symbol"] = symbol
    else:
        df["symbol"] = df["symbol"].fillna(symbol)

    # Parse datetime
    if "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce", utc=True)
    else:
        log.warning("No 'datetime' column found in candle data for %s", symbol)

    # Numeric columns
    _numeric_cols = ["open", "high", "low", "close", "turnover",
                     "pe_ratio", "turnover_rate", "change_rate"]
    for col in _numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

    if "volume" in df.columns:
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce").astype("Int64")

    # Fill optional columns with NaN if absent
    for optional_col in ["pe_ratio", "turnover_rate", "change_rate"]:
        if optional_col not in df.columns:
            df[optional_col] = np.nan

    # Sort chronologically, reset index
    if "datetime" in df.columns:
        df = df.sort_values("datetime").reset_index(drop=True)

    # Canonical column order
    base_cols = ["symbol", "datetime", "open", "high", "low", "close",
                 "volume", "turnover", "pe_ratio", "turnover_rate", "change_rate"]
    present = [c for c in base_cols if c in df.columns]
    extra = [c for c in df.columns if c not in present]
    return df[present + extra]


def normalize_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize a raw snapshot DataFrame returned by ``get_market_snapshot``.

    Parameters
    ----------
    df : pd.DataFrame
        Raw DataFrame from the moomoo SDK.

    Returns
    -------
    pd.DataFrame
    """
    if df is None or df.empty:
        log.warning("normalize_snapshot received empty DataFrame")
        return pd.DataFrame()

    rename_map = {k: v for k, v in _SNAPSHOT_RENAME.items() if k in df.columns}
    df = df.rename(columns=rename_map).copy()

    for col in ["last_price", "open_price", "high_price", "low_price",
                "prev_close_price", "turnover", "change_rate", "amplitude"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

    if "volume" in df.columns:
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce").astype("Int64")

    if "suspension" in df.columns:
        df["suspension"] = df["suspension"].astype(bool)

    return df.reset_index(drop=True)


def normalize_positions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize a raw position DataFrame returned by ``position_list_query``.

    Parameters
    ----------
    df : pd.DataFrame
        Raw DataFrame from the moomoo SDK.

    Returns
    -------
    pd.DataFrame
    """
    if df is None or df.empty:
        log.info("normalize_positions: no open positions")
        return pd.DataFrame()

    rename_map = {k: v for k, v in _POSITION_RENAME.items() if k in df.columns}
    df = df.rename(columns=rename_map).copy()

    float_cols = [
        "qty", "can_sell_qty", "cost_price", "market_val", "nominal_price",
        "unrealized_pl", "unrealized_pl_ratio", "realized_pl",
        "pl_ratio", "pl_val", "today_buy_qty", "today_buy_val",
        "today_sell_qty", "today_sell_val",
    ]
    for col in float_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

    if "cost_price_valid" in df.columns:
        df["cost_price_valid"] = df["cost_price_valid"].astype(bool)

    return df.reset_index(drop=True)


def normalize_accounts(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize a raw account list DataFrame returned by ``get_acc_list``.

    Parameters
    ----------
    df : pd.DataFrame
        Raw DataFrame from the moomoo SDK.

    Returns
    -------
    pd.DataFrame
    """
    if df is None or df.empty:
        log.warning("normalize_accounts: empty account list")
        return pd.DataFrame()

    df = df.copy()

    if "acc_id" in df.columns:
        df["acc_id"] = pd.to_numeric(df["acc_id"], errors="coerce").astype("Int64")

    return df.reset_index(drop=True)


def normalize_funds(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize a raw funds/accinfo DataFrame returned by ``accinfo_query``.

    Parameters
    ----------
    df : pd.DataFrame
        Raw DataFrame from the moomoo SDK.

    Returns
    -------
    pd.DataFrame
    """
    if df is None or df.empty:
        log.warning("normalize_funds: empty funds response")
        return pd.DataFrame()

    df = df.copy()

    float_cols = [
        "power", "max_power_short", "net_cash_power", "long_power", "short_power",
        "total_assets", "cash", "market_val", "unrealized_pl", "realized_pl",
        "frozen_cash", "avl_withdrawal_cash",
    ]
    for col in float_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

    return df.reset_index(drop=True)


def drop_all_nan_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows where every value is NaN."""
    return df.dropna(how="all").reset_index(drop=True)
