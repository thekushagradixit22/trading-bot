"""
bot/orders.py
~~~~~~~~~~~~~
Order logic layer — builds and dispatches orders via :class:`bot.client.BinanceClient`.

This module is the single place that knows:
- How to translate a :class:`bot.validators.ValidatedOrder` into a Binance API call.
- How to parse and normalise the raw API response into :class:`OrderResult`.
- How to pretty-print the result to the terminal.

Architecture note
-----------------
The ``OrderManager`` has NO knowledge of the CLI or argparse — it depends only
on the validated dataclass produced by :class:`bot.validators.OrderValidator`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from bot.client import BinanceClient
from bot.exceptions import OrderError
from bot.logging_config import get_logger
from bot.validators import ValidatedOrder

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Dataclass: order result
# ---------------------------------------------------------------------------


@dataclass
class OrderResult:
    """
    Normalised representation of a completed order response.

    Attributes:
        order_id:     Binance-assigned order ID.
        symbol:       Trading pair symbol.
        side:         ``"BUY"`` or ``"SELL"``.
        order_type:   ``"MARKET"``, ``"LIMIT"``, or ``"STOP_MARKET"``.
        status:       Order status string returned by Binance.
        executed_qty: Quantity that has been filled so far.
        avg_price:    Volume-weighted average fill price (None if unfilled).
        raw:          Complete raw API response dictionary.
        success:      Whether the order was accepted by the exchange.
        error:        Error message if the order failed (None on success).
    """

    order_id: int | str
    symbol: str
    side: str
    order_type: str
    status: str
    executed_qty: float
    avg_price: float | None
    raw: dict[str, Any]
    success: bool = True
    error: str | None = None


# ---------------------------------------------------------------------------
# Helper: parse raw Binance response
# ---------------------------------------------------------------------------


def _parse_response(raw: dict[str, Any]) -> OrderResult:
    """
    Parse a raw Binance futures order response into :class:`OrderResult`.

    Binance returns ``avgPrice`` as a string; it may be ``"0"`` for unfilled
    orders, so we convert it to ``None`` in that case.

    Args:
        raw: Raw dictionary from the Binance API.

    Returns:
        Populated :class:`OrderResult`.
    """
    order_id = raw.get("orderId", "N/A")
    symbol = raw.get("symbol", "N/A")
    side = raw.get("side", "N/A")
    order_type = raw.get("type", raw.get("origType", "N/A"))
    status = raw.get("status", "N/A")

    executed_qty_raw = raw.get("executedQty", "0")
    try:
        executed_qty = float(executed_qty_raw)
    except (TypeError, ValueError):
        executed_qty = 0.0

    avg_price_raw = raw.get("avgPrice", raw.get("price", "0"))
    try:
        avg_price_val = float(avg_price_raw)
        avg_price: float | None = avg_price_val if avg_price_val > 0 else None
    except (TypeError, ValueError):
        avg_price = None

    return OrderResult(
        order_id=order_id,
        symbol=symbol,
        side=side,
        order_type=order_type,
        status=status,
        executed_qty=executed_qty,
        avg_price=avg_price,
        raw=raw,
    )


# ---------------------------------------------------------------------------
# OrderManager
# ---------------------------------------------------------------------------


class OrderManager:
    """
    Orchestrates order placement using a :class:`BinanceClient`.

    Args:
        client: An initialised :class:`BinanceClient` instance.

    Example::

        client = BinanceClient()
        manager = OrderManager(client)
        result = manager.place(validated_order)
        manager.print_result(result)
    """

    def __init__(self, client: BinanceClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Main entry-point
    # ------------------------------------------------------------------

    def place(self, order: ValidatedOrder) -> OrderResult:
        """
        Place an order based on a :class:`ValidatedOrder` dataclass.

        Routing:
            - ``MARKET``      → :meth:`_place_market`
            - ``LIMIT``       → :meth:`_place_limit`
            - ``STOP_MARKET`` → :meth:`_place_stop_market`

        Args:
            order: Validated order parameters.

        Returns:
            :class:`OrderResult` with the parsed exchange response.

        Raises:
            OrderError:  If the order type is unrecognised (should not happen
                         after validation, but kept as safety net).
        """
        self._log_request_summary(order)

        dispatch = {
            "MARKET":      self._place_market,
            "LIMIT":       self._place_limit,
            "STOP_MARKET": self._place_stop_market,
        }

        handler = dispatch.get(order.order_type)
        if handler is None:
            raise OrderError(f"Unsupported order type: {order.order_type}")

        raw_response = handler(order)
        result = _parse_response(raw_response)

        logger.info(
            "Order placed successfully | orderId=%s status=%s "
            "executedQty=%s avgPrice=%s",
            result.order_id,
            result.status,
            result.executed_qty,
            result.avg_price,
        )
        return result

    # ------------------------------------------------------------------
    # Order type handlers
    # ------------------------------------------------------------------

    def _place_market(self, order: ValidatedOrder) -> dict[str, Any]:
        """Place a MARKET order."""
        logger.debug("Dispatching MARKET order for %s", order.symbol)
        return self._client.place_order(
            symbol=order.symbol,
            side=order.side,
            type="MARKET",
            quantity=order.quantity,
            **order.extra,
        )

    def _place_limit(self, order: ValidatedOrder) -> dict[str, Any]:
        """Place a LIMIT order (GTC time-in-force)."""
        logger.debug(
            "Dispatching LIMIT order for %s @ %s", order.symbol, order.price
        )
        return self._client.place_order(
            symbol=order.symbol,
            side=order.side,
            type="LIMIT",
            quantity=order.quantity,
            price=order.price,
            timeInForce="GTC",
            **order.extra,
        )

    def _place_stop_market(self, order: ValidatedOrder) -> dict[str, Any]:
        """Place a STOP_MARKET order (bonus feature)."""
        logger.debug(
            "Dispatching STOP_MARKET order for %s, stopPrice=%s",
            order.symbol,
            order.stop_price,
        )
        return self._client.place_order(
            symbol=order.symbol,
            side=order.side,
            type="STOP_MARKET",
            quantity=order.quantity,
            stopPrice=order.stop_price,
            **order.extra,
        )

    # ------------------------------------------------------------------
    # Logging helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _log_request_summary(order: ValidatedOrder) -> None:
        """Log a structured summary of the outgoing order."""
        parts = [
            f"symbol={order.symbol}",
            f"side={order.side}",
            f"type={order.order_type}",
            f"quantity={order.quantity}",
        ]
        if order.price is not None:
            parts.append(f"price={order.price}")
        if order.stop_price is not None:
            parts.append(f"stop_price={order.stop_price}")

        logger.info("Placing order | %s", " | ".join(parts))

    # ------------------------------------------------------------------
    # Terminal output
    # ------------------------------------------------------------------

    @staticmethod
    def print_result(result: OrderResult) -> None:
        """
        Print a clean, formatted summary of the order result to the terminal.

        Args:
            result: Completed :class:`OrderResult`.
        """
        sep = "─" * 55

        if result.success:
            status_icon = "✅"
            status_label = "ORDER PLACED SUCCESSFULLY"
        else:
            status_icon = "❌"
            status_label = "ORDER FAILED"

        print(f"\n{sep}")
        print(f"  {status_icon}  {status_label}")
        print(sep)
        print(f"  {'Order ID':<20}: {result.order_id}")
        print(f"  {'Symbol':<20}: {result.symbol}")
        print(f"  {'Side':<20}: {result.side}")
        print(f"  {'Type':<20}: {result.order_type}")
        print(f"  {'Status':<20}: {result.status}")
        print(f"  {'Executed Qty':<20}: {result.executed_qty}")

        if result.avg_price is not None:
            print(f"  {'Avg Price':<20}: {result.avg_price}")
        else:
            print(f"  {'Avg Price':<20}: N/A (order not yet filled)")

        if result.error:
            print(f"\n  ⚠  Error: {result.error}")

        print(sep)
        print()

    @staticmethod
    def print_request_summary(order: ValidatedOrder) -> None:
        """
        Print the outgoing order parameters to the terminal before submission.

        Args:
            order: :class:`ValidatedOrder` about to be placed.
        """
        sep = "─" * 55
        print(f"\n{sep}")
        print("  📤  REQUEST SUMMARY")
        print(sep)
        print(f"  {'Symbol':<20}: {order.symbol}")
        print(f"  {'Side':<20}: {order.side}")
        print(f"  {'Order Type':<20}: {order.order_type}")
        print(f"  {'Quantity':<20}: {order.quantity}")

        if order.price is not None:
            print(f"  {'Limit Price':<20}: {order.price}")
        if order.stop_price is not None:
            print(f"  {'Stop Price':<20}: {order.stop_price}")

        print(sep)
        print()
