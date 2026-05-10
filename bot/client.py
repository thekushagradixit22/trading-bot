"""
bot/client.py
~~~~~~~~~~~~~
Binance Futures Testnet client wrapper.

Responsibilities:
- Load credentials from environment variables.
- Construct a python-binance Client pointed at the testnet base URL.
- Expose raw futures order placement with robust error translation.
- Provide connection-test / ping utility.

All Binance exceptions are caught here and re-raised as domain-specific
exceptions defined in :mod:`bot.exceptions`.
"""

from __future__ import annotations

import os
import time
from typing import Any

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from dotenv import load_dotenv

from bot.exceptions import (
    APIError,
    AuthenticationError,
    NetworkError,
    OrderError,
)
from bot.logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TESTNET_BASE_URL: str = "https://testnet.binancefuture.com"
TESTNET_FUTURES_URL: str = "https://testnet.binancefuture.com"

# Binance API error codes that indicate authentication failure
_AUTH_ERROR_CODES: frozenset[int] = frozenset({-2014, -2015, -1022, -1100})

# Maximum retries for transient network errors
_MAX_RETRIES: int = 3
_RETRY_DELAY_S: float = 1.0


# ---------------------------------------------------------------------------
# BinanceClient
# ---------------------------------------------------------------------------


class BinanceClient:
    """
    Thin wrapper around :class:`binance.client.Client` configured for the
    Binance Futures Testnet.

    The client reads ``BINANCE_API_KEY`` and ``BINANCE_API_SECRET`` from the
    environment (or from a ``.env`` file loaded automatically).

    Args:
        env_file: Path to the ``.env`` file. Defaults to ``.env`` in the
                  current working directory.

    Raises:
        AuthenticationError: If the API key or secret is missing.

    Example::

        client = BinanceClient()
        client.ping()
    """

    def __init__(self, env_file: str = ".env") -> None:
        load_dotenv(dotenv_path=env_file, override=False)

        api_key = os.getenv("BINANCE_API_KEY", "").strip()
        api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

        if not api_key:
            raise AuthenticationError(
                "BINANCE_API_KEY is not set. "
                "Add it to your .env file or export it as an environment variable."
            )
        if not api_secret:
            raise AuthenticationError(
                "BINANCE_API_SECRET is not set. "
                "Add it to your .env file or export it as an environment variable."
            )

        logger.debug("Initialising Binance Futures Testnet client.")

        # python-binance Client with testnet flag
        self._client: Client = Client(
            api_key=api_key,
            api_secret=api_secret,
            testnet=True,
        )

        # Override futures base URL explicitly for USDT-M testnet
        self._client.FUTURES_URL = TESTNET_FUTURES_URL + "/fapi"

        logger.info("Binance Futures Testnet client ready. Base URL: %s", TESTNET_FUTURES_URL)

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def ping(self) -> bool:
        """
        Send a lightweight ping to verify connectivity.

        Returns:
            ``True`` if the exchange responded successfully.

        Raises:
            NetworkError: On connection failure.
            APIError:     On unexpected API response.
        """
        try:
            self._client.futures_ping()
            logger.info("Ping successful — exchange is reachable.")
            return True
        except BinanceRequestException as exc:
            raise NetworkError(
                f"Network error during ping: {exc}"
            ) from exc
        except BinanceAPIException as exc:
            raise APIError(str(exc), code=exc.code) from exc

    def get_server_time(self) -> int:
        """
        Return the exchange server time in milliseconds.

        Returns:
            Unix timestamp in milliseconds.
        """
        try:
            response = self._client.futures_time()
            return int(response["serverTime"])
        except (BinanceAPIException, BinanceRequestException) as exc:
            logger.warning("Could not fetch server time: %s", exc)
            return int(time.time() * 1000)

    # ------------------------------------------------------------------
    # Order placement
    # ------------------------------------------------------------------

    def place_order(self, **kwargs: Any) -> dict[str, Any]:
        """
        Place a futures order with automatic retry on transient network errors.

        All keyword arguments are forwarded directly to
        :meth:`binance.client.Client.futures_create_order`.

        Args:
            **kwargs: Binance futures order parameters (symbol, side, type,
                      quantity, price, stopPrice, timeInForce, …).

        Returns:
            Raw Binance API response dictionary.

        Raises:
            AuthenticationError: On authentication / signature errors.
            OrderError:          On order-rejection errors.
            NetworkError:        On repeated network failures.
            APIError:            On any other Binance API error.
        """
        last_exc: Exception | None = None

        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                logger.debug(
                    "Placing order (attempt %d/%d): %s",
                    attempt,
                    _MAX_RETRIES,
                    kwargs,
                )
                response: dict[str, Any] = self._client.futures_create_order(**kwargs)
                logger.debug("Raw API response: %s", response)
                return response

            except BinanceRequestException as exc:
                last_exc = exc
                logger.warning(
                    "Network error on attempt %d/%d: %s. Retrying in %.1fs …",
                    attempt,
                    _MAX_RETRIES,
                    exc,
                    _RETRY_DELAY_S,
                )
                if attempt < _MAX_RETRIES:
                    time.sleep(_RETRY_DELAY_S)

            except BinanceAPIException as exc:
                # Translate to domain exception immediately — no retry
                if exc.code in _AUTH_ERROR_CODES:
                    raise AuthenticationError(
                        f"Authentication failed: {exc.message}",
                        code=exc.code,
                    ) from exc

                # Order-level rejections (insufficient margin, invalid price…)
                if exc.code in {
                    -1013, -1111, -1117, -2010, -2011, -2013, -4003,
                    -4004, -4005, -4006, -4007, -4008, -4009, -4010,
                }:
                    raise OrderError(
                        f"Order rejected by exchange: {exc.message}",
                        code=exc.code,
                    ) from exc

                raise APIError(
                    f"Binance API error: {exc.message}",
                    code=exc.code,
                ) from exc

        # Exhausted retries
        raise NetworkError(
            f"Failed to place order after {_MAX_RETRIES} attempts. "
            f"Last error: {last_exc}"
        ) from last_exc

    # ------------------------------------------------------------------
    # Convenience property
    # ------------------------------------------------------------------

    @property
    def raw_client(self) -> Client:
        """Expose the underlying python-binance Client for advanced use."""
        return self._client
