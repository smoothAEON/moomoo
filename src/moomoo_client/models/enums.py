"""
Typed enums for moomoo_client.

These wrap the moomoo SDK string constants so callers use Python enums
instead of raw strings, enabling IDE autocompletion and typo detection.

The string values match what the moomoo SDK expects, so you can pass
``KlineType.K_DAY.value`` directly to SDK calls.
"""

from enum import Enum


class KlineType(str, Enum):
    """
    Candle / kline period types.

    Pass ``.value`` when the SDK requires a string, or use the enum member
    directly where the SDK accepts KLType constants.
    """

    K_1M = "K_1M"
    K_5M = "K_5M"
    K_15M = "K_15M"
    K_30M = "K_30M"
    K_60M = "K_60M"
    K_DAY = "K_DAY"
    K_WEEK = "K_WEEK"
    K_MON = "K_MON"


class AdjustType(str, Enum):
    """Price adjustment (split/dividend) mode for historical klines."""

    NONE = "NONE"           # unadjusted
    QFQ = "qfq"             # forward adjusted (前复权)
    HFQ = "hfq"             # backward adjusted (后复权)


class TradingEnvironment(str, Enum):
    """Trading account environment."""

    REAL = "REAL"
    SIMULATE = "SIMULATE"


class TradingMarket(str, Enum):
    """Trading market identifiers used in trade contexts."""

    US = "US"
    HK = "HK"
    CN = "CN"
    SG = "SG"
    AU = "AU"
    JP = "JP"


class SecurityFirm(str, Enum):
    """Security firm used for trade context authentication."""

    FUTUINC = "FUTUINC"     # Futu Securities (US)
    FUTUHK = "FUTUHK"       # Futu Securities (HK)
    FUTUSG = "FUTUSG"       # Futu Securities (SG)
    FUTUJP = "FUTUJP"       # Futu Securities (JP)
    FUTUAU = "FUTUAU"       # Futu Securities (AU)
    NONE = "NONE"


class OutputFormat(str, Enum):
    """CLI output format choices."""

    TABLE = "table"
    CSV = "csv"
    PARQUET = "parquet"
