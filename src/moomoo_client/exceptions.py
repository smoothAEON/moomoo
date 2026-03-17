"""
Custom exception hierarchy for moomoo_client.

All SDK errors are translated into these typed exceptions so callers
never need to parse raw moomoo return codes or string messages.
"""


class MoomooClientError(Exception):
    """Base class for all moomoo_client errors."""


class MoomooConfigError(MoomooClientError):
    """Raised when required configuration values are missing or invalid."""


class MoomooConnectionError(MoomooClientError):
    """Raised when the SDK cannot connect to OpenD or the connection is lost."""


class MoomooAPIError(MoomooClientError):
    """
    Raised when the moomoo API returns a non-OK return code.

    Attributes
    ----------
    ret_code : int
        The raw return code from the moomoo SDK.
    message : str
        Human-readable description of the error.
    """

    def __init__(self, message: str, ret_code: int | None = None) -> None:
        self.ret_code = ret_code
        super().__init__(message)


class MoomooSubscriptionError(MoomooAPIError):
    """
    Raised when a quote method fails because the symbol is not subscribed,
    or the account has exceeded its subscription quota.

    Check your moomoo subscription tier and the quota shown in OpenD logs.
    """


class MoomooAuthError(MoomooClientError):
    """Raised when trade unlock fails (wrong password or unlock not called)."""


class MoomooDataError(MoomooClientError):
    """Raised when the API returns data that cannot be parsed or normalized."""


class MoomooRetryExhausted(MoomooConnectionError):
    """Raised after all retry attempts for a transient failure are exhausted."""
