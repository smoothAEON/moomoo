"""
AccountService — account list, funds, and positions.

All methods receive a live ``moomoo.OpenSecTradeContext`` (provided by the
caller via ``TradeContextManager``) and return clean ``pandas.DataFrame``
objects.  No context lifecycle management happens here.

Extension points
----------------
The service is structured so the following can be added without breaking
existing callers:

- ``get_order_list()`` — open orders
- ``get_history_orders()`` — historical order records
- ``get_deal_list()`` — trade executions (fills)
- ``place_order()`` — order placement (requires unlock_trade first)
- ``modify_order()`` / ``cancel_order()``

These would each be new methods on this class or on a sibling ``OrderService``.
"""

import logging
from typing import Optional, Union

import pandas as pd

import moomoo as ft

from moomoo_client.config import Settings
from moomoo_client.exceptions import MoomooAPIError, MoomooAuthError
from moomoo_client.utils.dataframe_utils import (
    normalize_accounts,
    normalize_funds,
    normalize_positions,
)

log = logging.getLogger(__name__)


def _resolve_trd_env(trd_env_str: str) -> ft.TrdEnv:
    """Map a config string like ``"SIMULATE"`` to the moomoo TrdEnv constant."""
    mapping: dict[str, ft.TrdEnv] = {
        "REAL": ft.TrdEnv.REAL,
        "SIMULATE": ft.TrdEnv.SIMULATE,
    }
    result = mapping.get(trd_env_str.upper())
    if result is None:
        raise ValueError(
            f"Unknown TrdEnv='{trd_env_str}'. Valid values: {list(mapping.keys())}"
        )
    return result


class AccountService:
    """
    Fetch account information using an open TradeContext.

    Parameters
    ----------
    trade_ctx : ft.OpenSecTradeContext
        An already-open trade context (provided by ``TradeContextManager``).
    settings : Settings
        Application settings (used for defaults like trd_env).
    """

    def __init__(
        self,
        trade_ctx: ft.OpenSecTradeContext,
        settings: Settings,
    ) -> None:
        self._ctx = trade_ctx
        self._settings = settings

    # ── A. Account list ───────────────────────────────────────────────────────

    def get_account_list(self) -> pd.DataFrame:
        """
        Fetch all trading accounts accessible under the current OpenD login.

        Returns
        -------
        pd.DataFrame
            Columns include: acc_id, trd_env, acc_type, card_num,
            security_firm, trd_market_auth.

        Raises
        ------
        MoomooAPIError
            On non-OK return code.
        """
        log.info("Fetching account list …")
        ret, data = self._ctx.get_acc_list()

        if ret != ft.RET_OK:
            raise MoomooAPIError(
                f"get_acc_list failed: {data}", ret_code=ret
            )

        df = normalize_accounts(data)
        log.info("Account list fetched: %d accounts", len(df))
        return df

    # ── B. Account funds ──────────────────────────────────────────────────────

    def get_account_funds(
        self,
        acc_id: int = 0,
        acc_index: int = 0,
        trd_env: Optional[str] = None,
        currency: Optional[ft.Currency] = None,
        refresh_cache: bool = False,
    ) -> pd.DataFrame:
        """
        Fetch account balance / fund information.

        Parameters
        ----------
        acc_id : int
            Specific account ID.  ``0`` means use the first account in the
            account list (``acc_index`` is used to select).
        acc_index : int
            Zero-based index into the account list when ``acc_id`` is ``0``.
        trd_env : str, optional
            Override for trading environment (``"REAL"`` or ``"SIMULATE"``).
            Defaults to ``settings.trd_env``.
        currency : ft.Currency, optional
            Currency to use for aggregation.  Defaults to ``ft.Currency.USD``
            for US accounts.
        refresh_cache : bool
            Force a cache refresh on the OpenD side.

        Returns
        -------
        pd.DataFrame
            Columns: power, max_power_short, net_cash_power, long_power,
            short_power, total_assets, cash, market_val, unrealized_pl,
            realized_pl, frozen_cash, avl_withdrawal_cash, …

        Raises
        ------
        MoomooAPIError
            On non-OK return code.
        """
        env_str = trd_env or self._settings.trd_env
        trd_env_val = _resolve_trd_env(env_str)
        currency_val = currency or ft.Currency.USD

        log.info(
            "Fetching account funds: acc_id=%d acc_index=%d trd_env=%s currency=%s",
            acc_id,
            acc_index,
            env_str,
            currency_val,
        )

        ret, data = self._ctx.accinfo_query(
            trd_env=trd_env_val,
            acc_id=acc_id,
            acc_index=acc_index,
            refresh_cache=refresh_cache,
            currency=currency_val,
        )

        if ret != ft.RET_OK:
            raise MoomooAPIError(
                f"accinfo_query failed: {data}", ret_code=ret
            )

        df = normalize_funds(data)
        log.info("Account funds fetched: %d rows", len(df))
        return df

    # ── C. Positions ──────────────────────────────────────────────────────────

    def get_positions(
        self,
        symbol: str = "",
        trd_env: Optional[str] = None,
        acc_id: int = 0,
        acc_index: int = 0,
        refresh_cache: bool = False,
    ) -> pd.DataFrame:
        """
        Fetch current open positions.

        Parameters
        ----------
        symbol : str
            Filter to a specific symbol (e.g. ``"US.NVDA"``).  Empty string
            returns all positions.
        trd_env : str, optional
            Override trading environment.  Defaults to ``settings.trd_env``.
        acc_id : int
            Specific account ID.  ``0`` means use acc_index.
        acc_index : int
            Zero-based index into account list when acc_id is ``0``.
        refresh_cache : bool
            Force a cache refresh on the OpenD side.

        Returns
        -------
        pd.DataFrame
            Columns: code, stock_name, qty, can_sell_qty, cost_price,
            cost_price_valid, market_val, nominal_price, unrealized_pl,
            unrealized_pl_ratio, realized_pl, pl_ratio, pl_val,
            today_buy_qty, today_buy_val, today_sell_qty, today_sell_val,
            position_side.

            Returns an **empty DataFrame** if there are no open positions
            (this is not an error).

        Raises
        ------
        MoomooAPIError
            On non-OK return code.
        """
        env_str = trd_env or self._settings.trd_env
        trd_env_val = _resolve_trd_env(env_str)

        log.info(
            "Fetching positions: symbol='%s' acc_id=%d trd_env=%s",
            symbol or "(all)",
            acc_id,
            env_str,
        )

        ret, data = self._ctx.position_list_query(
            code=symbol,
            trd_env=trd_env_val,
            acc_id=acc_id,
            acc_index=acc_index,
            refresh_cache=refresh_cache,
        )

        if ret != ft.RET_OK:
            raise MoomooAPIError(
                f"position_list_query failed: {data}", ret_code=ret
            )

        df = normalize_positions(data)
        log.info("Positions fetched: %d open positions", len(df))
        return df

    # ── D. Future extension stubs ─────────────────────────────────────────────
    # The methods below are documented stubs.  Uncomment and implement when
    # order execution support is needed.

    # def get_order_list(self, ...): ...
    # def get_history_orders(self, ...): ...
    # def get_deal_list(self, ...): ...
    # def place_order(self, ...): ...
    # def modify_order(self, ...): ...
    # def cancel_order(self, ...): ...
