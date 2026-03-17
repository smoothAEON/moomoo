"""
TypedDict schemas for moomoo_client return types.

These serve as documented contracts for what each service method returns.
They are not enforced at runtime — they are type hints for mypy / IDE support.
"""

from typing import Optional, TypedDict


class CandleRow(TypedDict):
    """A single candle / kline row as returned by MarketDataService."""

    symbol: str
    datetime: str            # ISO-8601 string; consumers parse as needed
    open: float
    high: float
    low: float
    close: float
    volume: int
    turnover: float
    pe_ratio: Optional[float]
    turnover_rate: Optional[float]
    change_rate: Optional[float]


class SnapshotRow(TypedDict):
    """A single market snapshot / quote row."""

    symbol: str
    update_time: str
    last_price: float
    open_price: float
    high_price: float
    low_price: float
    volume: int
    turnover: float
    prev_close_price: float
    change_rate: Optional[float]
    amplitude: Optional[float]
    suspension: bool


class AccountRow(TypedDict):
    """A single account record from the account list."""

    acc_id: int
    trd_env: str
    acc_type: str
    card_num: str
    security_firm: str
    trd_market_auth: str


class FundRow(TypedDict):
    """Account fund / balance information."""

    power: float                  # buying power
    max_power_short: float
    net_cash_power: float
    long_power: float
    short_power: float
    total_assets: float
    cash: float
    market_val: float
    unrealized_pl: float
    realized_pl: float


class PositionRow(TypedDict):
    """A single open position."""

    code: str
    stock_name: str
    qty: float
    can_sell_qty: float
    cost_price: float
    cost_price_valid: bool
    market_val: float
    nominal_price: float
    unrealized_pl: float
    unrealized_pl_ratio: float
    realized_pl: float
    pl_ratio: float
    pl_val: float
    today_buy_qty: float
    today_buy_val: float
    today_sell_qty: float
    today_sell_val: float
    position_side: str


# ── Future stubs (order execution — not yet implemented) ─────────────────────

class OrderRow(TypedDict):
    """Stub for future order list queries."""

    order_id: str
    code: str
    stock_name: str
    trd_side: str
    order_type: str
    order_status: str
    qty: float
    price: float
    create_time: str
    updated_time: str
    dealt_qty: float
    dealt_avg_price: float


class PlaceOrderRequest(TypedDict):
    """Stub for future order placement requests."""

    code: str
    qty: float
    price: float
    trd_side: str              # "BUY" | "SELL"
    order_type: str            # "NORMAL" | "MARKET" etc.
    trd_env: str
    acc_id: int
