"""
bot/validators.py
~~~~~~~~~~~~~~~~~
Input validation layer for all order parameters.

Validation is performed before any network call is made, so errors are
reported quickly without wasting API quota.

All public methods raise :class:`bot.exceptions.ValidationError` on failure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Final

from bot.exceptions import ValidationError
from bot.logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Constants / allowed values
# ---------------------------------------------------------------------------

SUPPORTED_SIDES: Final[frozenset[str]] = frozenset({"BUY", "SELL"})

SUPPORTED_ORDER_TYPES: Final[frozenset[str]] = frozenset(
    {"MARKET", "LIMIT", "STOP_MARKET"}
)

# Binance Futures symbol pattern: uppercase letters only, ends with USDT/BUSD/BNB etc.
_SYMBOL_RE: re.Pattern[str] = re.compile(r"^[A-Z]{2,20}$")

# Quantity / price constraints
MIN_QUANTITY: Final[float] = 1e-8
MAX_QUANTITY: Final[float] = 1_000_000.0

MIN_PRICE: Final[float] = 1e-8
MAX_PRICE: Final[float] = 10_000_000.0

MIN_STOP_PRICE: Final[float] = 1e-8
MAX_STOP_PRICE: Final[float] = 10_000_000.0


# ---------------------------------------------------------------------------
# Dataclass: validated order parameters
# ---------------------------------------------------------------------------


@dataclass
class ValidatedOrder:
    """
    Holds validated and normalised order parameters.

    Attributes:
        symbol:     Trading pair, e.g. ``"BTCUSDT"``.
        side:       ``"BUY"`` or ``"SELL"``.
        order_type: ``"MARKET"``, ``"LIMIT"``, or ``"STOP_MARKET"``.
        quantity:   Positive float representing base-asset amount.
        price:      Limit price (required for LIMIT orders; None otherwise).
        stop_price: Trigger price (required for STOP_MARKET; None otherwise).
        extra:      Arbitrary extra kwargs forwarded to the API.
    """

    symbol: str
    side: str
    order_type: str
    quantity: float
    price: float | None = None
    stop_price: float | None = None
    extra: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Validator class
# ---------------------------------------------------------------------------


class OrderValidator:
    """
    Validates raw CLI / programmatic inputs and returns a
    :class:`ValidatedOrder` dataclass on success.

    Example::

        validator = OrderValidator()
        order = validator.validate(
            symbol="BTCUSDT",
            side="BUY",
            order_type="LIMIT",
            quantity=0.001,
            price=95000.0,
        )
    """

    # ------------------------------------------------------------------
    # Public entry-point
    # ------------------------------------------------------------------

    def validate(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        stop_price: float | None = None,
    ) -> ValidatedOrder:
        """
        Validate all order parameters and return a :class:`ValidatedOrder`.

        Args:
            symbol:     Trading pair symbol (e.g. ``"BTCUSDT"``).
            side:       Order side — ``"BUY"`` or ``"SELL"``.
            order_type: ``"MARKET"``, ``"LIMIT"``, or ``"STOP_MARKET"``.
            quantity:   Base-asset quantity to trade.
            price:      Limit price (mandatory for LIMIT orders).
            stop_price: Stop/trigger price (mandatory for STOP_MARKET).

        Returns:
            :class:`ValidatedOrder` with normalised values.

        Raises:
            ValidationError: If any parameter is invalid.
        """
        logger.debug(
            "Validating order params | symbol=%s side=%s type=%s qty=%s "
            "price=%s stop_price=%s",
            symbol,
            side,
            order_type,
            quantity,
            price,
            stop_price,
        )

        symbol = self._validate_symbol(symbol)
        side = self._validate_side(side)
        order_type = self._validate_order_type(order_type)
        quantity = self._validate_quantity(quantity)
        price = self._validate_price(price, order_type)
        stop_price = self._validate_stop_price(stop_price, order_type)

        logger.debug("Validation passed for %s %s %s", order_type, side, symbol)

        return ValidatedOrder(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValidationError("Symbol must be a non-empty string.")
        symbol = symbol.strip().upper()
        if not _SYMBOL_RE.match(symbol):
            raise ValidationError(
                f"Symbol '{symbol}' is invalid. Use uppercase letters only, "
                f"e.g. BTCUSDT."
            )
        return symbol

    @staticmethod
    def _validate_side(side: str) -> str:
        if not isinstance(side, str):
            raise ValidationError("Side must be a string.")
        side = side.strip().upper()
        if side not in SUPPORTED_SIDES:
            raise ValidationError(
                f"Side '{side}' is not supported. Choose from: "
                f"{', '.join(sorted(SUPPORTED_SIDES))}."
            )
        return side

    @staticmethod
    def _validate_order_type(order_type: str) -> str:
        if not isinstance(order_type, str):
            raise ValidationError("Order type must be a string.")
        order_type = order_type.strip().upper()
        if order_type not in SUPPORTED_ORDER_TYPES:
            raise ValidationError(
                f"Order type '{order_type}' is not supported. Choose from: "
                f"{', '.join(sorted(SUPPORTED_ORDER_TYPES))}."
            )
        return order_type

    @staticmethod
    def _validate_quantity(quantity: float | str) -> float:
        try:
            quantity = float(quantity)
        except (TypeError, ValueError):
            raise ValidationError(
                f"Quantity '{quantity}' is not a valid number."
            )
        if quantity < MIN_QUANTITY:
            raise ValidationError(
                f"Quantity {quantity} is too small. Minimum is {MIN_QUANTITY}."
            )
        if quantity > MAX_QUANTITY:
            raise ValidationError(
                f"Quantity {quantity} exceeds maximum allowed ({MAX_QUANTITY})."
            )
        return quantity

    @staticmethod
    def _validate_price(
        price: float | str | None,
        order_type: str,
    ) -> float | None:
        if order_type == "LIMIT":
            if price is None:
                raise ValidationError(
                    "Price is required for LIMIT orders. "
                    "Provide --price <value>."
                )
            try:
                price = float(price)
            except (TypeError, ValueError):
                raise ValidationError(
                    f"Price '{price}' is not a valid number."
                )
            if price < MIN_PRICE:
                raise ValidationError(
                    f"Price {price} is too small. Minimum is {MIN_PRICE}."
                )
            if price > MAX_PRICE:
                raise ValidationError(
                    f"Price {price} exceeds maximum allowed ({MAX_PRICE})."
                )
            return price

        if price is not None:
            logger.warning(
                "Price value %s supplied for %s order and will be ignored.",
                price,
                order_type,
            )
        return None

    @staticmethod
    def _validate_stop_price(
        stop_price: float | str | None,
        order_type: str,
    ) -> float | None:
        if order_type == "STOP_MARKET":
            if stop_price is None:
                raise ValidationError(
                    "Stop price is required for STOP_MARKET orders. "
                    "Provide --stop_price <value>."
                )
            try:
                stop_price = float(stop_price)
            except (TypeError, ValueError):
                raise ValidationError(
                    f"Stop price '{stop_price}' is not a valid number."
                )
            if stop_price < MIN_STOP_PRICE:
                raise ValidationError(
                    f"Stop price {stop_price} is too small."
                )
            if stop_price > MAX_STOP_PRICE:
                raise ValidationError(
                    f"Stop price {stop_price} exceeds maximum allowed."
                )
            return stop_price

        if stop_price is not None:
            logger.warning(
                "Stop price %s supplied for %s order and will be ignored.",
                stop_price,
                order_type,
            )
        return None
