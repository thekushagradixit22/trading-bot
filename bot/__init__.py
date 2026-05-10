"""
trading_bot.bot
~~~~~~~~~~~~~~~
Core package for the Binance Futures Testnet trading bot.
Exposes primary components for external usage.
"""

from bot.client import BinanceClient
from bot.orders import OrderManager
from bot.validators import OrderValidator
from bot.exceptions import (
    TradingBotError,
    ValidationError,
    AuthenticationError,
    APIError,
    NetworkError,
    OrderError,
)

__all__ = [
    "BinanceClient",
    "OrderManager",
    "OrderValidator",
    "TradingBotError",
    "ValidationError",
    "AuthenticationError",
    "APIError",
    "NetworkError",
    "OrderError",
]

__version__ = "1.0.0"
__author__ = "Trading Bot"
