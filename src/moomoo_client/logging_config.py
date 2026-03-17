"""
Structured logging configuration for moomoo_client.

Call ``configure_logging()`` once at application startup (CLI entry point
or script top-level). All modules obtain loggers via::

    import logging
    log = logging.getLogger(__name__)

This keeps log output consistent and controllable from a single place.
"""

import logging
import sys
from typing import Optional


_LOG_FORMAT = (
    "%(asctime)s  %(levelname)-8s  %(name)-40s  %(message)s"
)
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def configure_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
) -> None:
    """
    Configure root logger with a consistent format.

    Parameters
    ----------
    level : str
        Log level string — DEBUG, INFO, WARNING, ERROR, CRITICAL.
    log_file : str, optional
        If provided, also write log output to this file path.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stdout),
    ]

    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=numeric_level,
        format=_LOG_FORMAT,
        datefmt=_DATE_FORMAT,
        handlers=handlers,
        force=True,  # re-configure if already configured
    )

    # Suppress noisy third-party loggers unless we're at DEBUG level
    if numeric_level > logging.DEBUG:
        logging.getLogger("urllib3").setLevel(logging.WARNING)
        logging.getLogger("asyncio").setLevel(logging.WARNING)
        # moomoo SDK emits its own internal logs; keep them at WARNING unless debugging
        logging.getLogger("moomoo").setLevel(logging.WARNING)

    logging.getLogger(__name__).debug(
        "Logging configured at level=%s log_file=%s", level, log_file
    )
