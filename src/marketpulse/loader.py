"""Choose where prices come from: cache, then Yahoo Finance, then the offline snapshot."""

import logging
import os
import threading
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from marketpulse.config import Market
from marketpulse.providers import (
    PriceHistory,
    PriceProvider,
    ProviderError,
    SampleProvider,
    YahooProvider,
)
from marketpulse.providers.base import normalise

logger = logging.getLogger(__name__)

CACHE_SECONDS = 3600
_lock = threading.Lock()


def cache_dir() -> Path:
    """Folder of the local cache. Override it with ``MARKETPULSE_CACHE``."""
    return Path(os.environ.get("MARKETPULSE_CACHE", ".cache"))


def is_offline() -> bool:
    """True when ``MARKETPULSE_OFFLINE=1`` asks to stay away from the network."""
    return os.environ.get("MARKETPULSE_OFFLINE", "0") == "1"


def _read_cache(market: Market) -> PriceHistory | None:
    path = cache_dir() / f"{market.key}.csv"
    try:
        saved_at = path.stat().st_mtime
        if time.time() - saved_at > CACHE_SECONDS:
            return None
        raw = pd.read_csv(path, index_col="date", parse_dates=["date"])
        prices = normalise(raw, market.symbols)
    except (OSError, ValueError, ProviderError):
        return None  # A missing or damaged cache is simply downloaded again.
    return PriceHistory(prices, "Yahoo Finance", datetime.fromtimestamp(saved_at), True)


def _write_cache(market: Market, prices: pd.DataFrame) -> None:
    path = cache_dir() / f"{market.key}.csv"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        prices.to_csv(temporary)
        temporary.replace(path)
    except OSError as error:
        logger.warning("Prices were not cached: %s", error)


def load_prices(
    market: Market,
    *,
    refresh: bool = False,
    live: PriceProvider | None = None,
    fallback: PriceProvider | None = None,
) -> PriceHistory:
    """Return one year of closing prices for every symbol of ``market``.

    The result always says where it comes from, so the interface can tell the reader when
    it is showing the offline snapshot instead of fresh prices.
    """
    fallback = fallback or SampleProvider()
    if is_offline():
        return fallback.fetch(market)

    with _lock:  # Two browser tabs must not start the same download twice.
        cached = None if refresh else _read_cache(market)
        if cached:
            return cached
        try:
            history = (live or YahooProvider()).fetch(market)
        except ProviderError as error:
            logger.warning("%s. Using the offline snapshot.", error)
            return fallback.fetch(market)
        _write_cache(market, history.prices)
        return history
