#!/usr/bin/env python3
"""
cli.py
~~~~~~
Command-line interface for the Binance Futures Testnet trading bot.

Usage examples
--------------
MARKET order::

    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

LIMIT order::

    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 95000

STOP_MARKET order (bonus)::

    python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop_price 88000

Global options::

    --log-level   Override console log level (DEBUG / INFO / WARNING)
    --no-ping     Skip the connectivity ping before placing the order
"""

from __future__ import annotations

import argparse
import signal
import sys
from typing import NoReturn

from bot.client import BinanceClient
from bot.exceptions import (
    APIError,
    AuthenticationError,
    NetworkError,
    OrderError,
    TradingBotError,
    ValidationError,
)
from bot.logging_config import get_logger, setup_logging
from bot.orders import OrderManager
from bot.validators import OrderValidator

# ---------------------------------------------------------------------------
# Graceful shutdown
# ---------------------------------------------------------------------------


def _handle_sigint(signum: int, frame: object) -> NoReturn:  # noqa: ARG001
    print("\n\n⚡  Interrupted by user. Exiting cleanly.")
    sys.exit(0)


signal.signal(signal.SIGINT, _handle_sigint)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    """Construct and return the CLI argument parser."""

    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=(
            "Binance Futures Testnet Trading Bot — place MARKET, LIMIT, "
            "and STOP_MARKET orders from the command line."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py --symbol BTCUSDT --side BUY  --type MARKET     --quantity 0.001
  python cli.py --symbol BTCUSDT --side SELL --type LIMIT       --quantity 0.001 --price 95000
  python cli.py --symbol ETHUSDT --side SELL --type STOP_MARKET --quantity 0.01  --stop_price 2800
        """,
    )

    # ---- Required order arguments ----------------------------------------
    order_group = parser.add_argument_group("Order Parameters")

    order_group.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help="Trading pair symbol, e.g. BTCUSDT, ETHUSDT.",
    )
    order_group.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        metavar="SIDE",
        help="Order side: BUY or SELL.",
    )
    order_group.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        metavar="TYPE",
        help="Order type: MARKET, LIMIT, or STOP_MARKET.",
    )
    order_group.add_argument(
        "--quantity",
        required=True,
        type=float,
        metavar="QTY",
        help="Base-asset quantity to trade (e.g. 0.001 for BTC).",
    )

    # ---- Optional price arguments ------------------------------------------
    price_group = parser.add_argument_group("Price Parameters")

    price_group.add_argument(
        "--price",
        type=float,
        default=None,
        metavar="PRICE",
        help="Limit price. Required for LIMIT orders.",
    )
    price_group.add_argument(
        "--stop_price",
        type=float,
        default=None,
        metavar="STOP_PRICE",
        help="Stop/trigger price. Required for STOP_MARKET orders.",
    )

    # ---- Operational options -----------------------------------------------
    ops_group = parser.add_argument_group("Operational Options")

    ops_group.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        metavar="LEVEL",
        help="Console log verbosity (default: INFO).",
    )
    ops_group.add_argument(
        "--no-ping",
        action="store_true",
        default=False,
        help="Skip the connectivity ping before placing the order.",
    )

    return parser


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    """
    Application entry-point.

    Returns:
        Exit code (0 = success, 1 = failure).
    """
    parser = _build_parser()
    args = parser.parse_args()

    # ---- Logging -----------------------------------------------------------
    import logging

    log_level = getattr(logging, args.log_level.upper(), logging.INFO)
    setup_logging(console_level=log_level)
    logger = get_logger(__name__)

    logger.debug("CLI arguments received: %s", vars(args))

    # ---- Banner ------------------------------------------------------------
    print("\n╔══════════════════════════════════════════════════════╗")
    print("║     Binance Futures Testnet — Trading Bot v1.0      ║")
    print("╚══════════════════════════════════════════════════════╝\n")

    try:
        # ---- Validate inputs -----------------------------------------------
        logger.info("Validating order parameters …")
        validator = OrderValidator()
        validated = validator.validate(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
        logger.info("Validation passed.")

        # ---- Initialise client ---------------------------------------------
        logger.info("Initialising Binance Futures Testnet client …")
        client = BinanceClient()

        # ---- Connectivity ping ---------------------------------------------
        if not args.no_ping:
            logger.info("Pinging exchange …")
            client.ping()

        # ---- Place order ---------------------------------------------------
        manager = OrderManager(client)
        manager.print_request_summary(validated)

        logger.info("Submitting order to exchange …")
        result = manager.place(validated)

        manager.print_result(result)

        logger.info("Session complete.")
        return 0

    # ---- Domain errors ----------------------------------------------------
    except ValidationError as exc:
        logger.error("Validation error: %s", exc)
        print(f"\n❌  Validation Error: {exc}\n")
        return 1

    except AuthenticationError as exc:
        logger.error("Authentication error: %s", exc)
        print(
            f"\n❌  Authentication Error: {exc}\n"
            "   → Check BINANCE_API_KEY and BINANCE_API_SECRET in your .env file.\n"
        )
        return 1

    except OrderError as exc:
        logger.error("Order error (code=%s): %s", exc.code, exc)
        print(f"\n❌  Order Error [{exc.code}]: {exc}\n")
        return 1

    except NetworkError as exc:
        logger.error("Network error: %s", exc)
        print(
            f"\n❌  Network Error: {exc}\n"
            "   → Check your internet connection and try again.\n"
        )
        return 1

    except APIError as exc:
        logger.error("API error (code=%s): %s", exc.code, exc)
        print(f"\n❌  Binance API Error [{exc.code}]: {exc}\n")
        return 1

    except TradingBotError as exc:
        logger.error("Unexpected bot error: %s", exc)
        print(f"\n❌  Error: {exc}\n")
        return 1

    except KeyboardInterrupt:
        print("\n\n⚡  Interrupted by user. Exiting.")
        return 0

    except Exception as exc:  # noqa: BLE001
        logger.exception("Unhandled exception: %s", exc)
        print(f"\n❌  Unexpected error: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
