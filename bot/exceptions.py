"""
bot/exceptions.py
~~~~~~~~~~~~~~~~~
Custom exception hierarchy for the trading bot.

All exceptions inherit from TradingBotError to allow callers to catch
every application-level error with a single except clause if desired.
"""


class TradingBotError(Exception):
    """
    Base exception for all trading bot errors.

    Attributes:
        message: Human-readable description of the error.
        code:    Optional error code (e.g., Binance API error code).
    """

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code

    def __str__(self) -> str:
        if self.code is not None:
            return f"[{self.code}] {self.message}"
        return self.message


class ValidationError(TradingBotError):
    """
    Raised when user-supplied CLI arguments fail validation.

    Examples:
        - Unsupported symbol format
        - Negative or zero quantity
        - Missing price for LIMIT order
    """


class AuthenticationError(TradingBotError):
    """
    Raised when Binance rejects the API key / secret.

    Typical Binance code: -2014 (API-key format invalid),
                          -1022 (Signature invalid).
    """


class APIError(TradingBotError):
    """
    Raised for Binance API errors that are not authentication-related.

    Wraps BinanceAPIException so upper layers stay decoupled from the
    python-binance library.
    """


class NetworkError(TradingBotError):
    """
    Raised when a network-level failure occurs (timeout, DNS, etc.).

    Wraps BinanceRequestException and generic connection errors.
    """


class OrderError(TradingBotError):
    """
    Raised when an order cannot be placed or is rejected by the exchange.

    Examples:
        - Insufficient margin
        - Price out of allowed range
        - Symbol not tradable on futures
    """
