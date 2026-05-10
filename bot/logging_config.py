"""
bot/logging_config.py
~~~~~~~~~~~~~~~~~~~~~
Centralized logging configuration for the trading bot.

Format: timestamp | level | module | message

Log output goes to:
  - Console (INFO and above, coloured for readability)
  - logs/trading_bot.log (DEBUG and above, plain text, rotating)

Usage::

    from bot.logging_config import setup_logging, get_logger

    setup_logging()                    # call once at application start
    logger = get_logger(__name__)      # use anywhere in the codebase
"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

LOG_DIR: Path = Path(__file__).parent.parent / "logs"
LOG_FILE: Path = LOG_DIR / "trading_bot.log"

LOG_FORMAT: str = "%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s"
DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"

MAX_BYTES: int = 5 * 1024 * 1024   # 5 MB per log file
BACKUP_COUNT: int = 3               # keep 3 rotated files


# ---------------------------------------------------------------------------
# ANSI colour helper (console handler only)
# ---------------------------------------------------------------------------

_COLOURS: dict[int, str] = {
    logging.DEBUG:    "\033[36m",    # Cyan
    logging.INFO:     "\033[32m",    # Green
    logging.WARNING:  "\033[33m",    # Yellow
    logging.ERROR:    "\033[31m",    # Red
    logging.CRITICAL: "\033[35m",    # Magenta
}
_RESET: str = "\033[0m"


class _ColouredFormatter(logging.Formatter):
    """Formatter that prepends ANSI colour codes to the level name."""

    def format(self, record: logging.LogRecord) -> str:
        colour = _COLOURS.get(record.levelno, "")
        record.levelname = f"{colour}{record.levelname}{_RESET}"
        return super().format(record)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_configured: bool = False


def setup_logging(
    console_level: int = logging.INFO,
    file_level: int = logging.DEBUG,
) -> None:
    """
    Configure the root logger with a rotating file handler and a
    console handler.

    This function is idempotent — calling it more than once is safe.

    Args:
        console_level: Minimum level written to stdout (default INFO).
        file_level:    Minimum level written to the log file (default DEBUG).
    """
    global _configured
    if _configured:
        return

    # Ensure log directory exists
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)  # handlers filter independently

    # ---- File handler -------------------------------------------------------
    file_handler = RotatingFileHandler(
        filename=str(LOG_FILE),
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(file_level)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))

    # ---- Console handler ----------------------------------------------------
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(console_level)
    use_colour = sys.stdout.isatty() and os.name != "nt"
    if use_colour:
        console_handler.setFormatter(
            _ColouredFormatter(LOG_FORMAT, datefmt=DATE_FORMAT)
        )
    else:
        console_handler.setFormatter(
            logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
        )

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # Silence noisy third-party loggers
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("binance").setLevel(logging.WARNING)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """
    Return a logger with the given name.

    Args:
        name: Typically ``__name__`` from the calling module.

    Returns:
        A :class:`logging.Logger` instance.
    """
    return logging.getLogger(name)
