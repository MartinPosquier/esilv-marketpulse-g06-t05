"""The contract every provider follows."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import pandas as pd

from marketpulse.config import Market


class ProviderError(RuntimeError):
    """The provider could not return usable prices."""


@dataclass(frozen=True)
class PriceHistory:
    """Closing prices: one row per day, one column per symbol."""

    prices: pd.DataFrame
    source: str
    retrieved_at: datetime
    is_live: bool


class PriceProvider(Protocol):
    """Anything able to load the prices of a market."""

    def fetch(self, market: Market) -> PriceHistory: ...


def normalise(prices: pd.DataFrame, symbols: list[str]) -> pd.DataFrame:
    """Check and clean a raw table so that every provider returns the same shape.

    Dates lose their time zone, duplicated days keep the last value, and columns follow
    the order of ``symbols``. Missing prices stay missing: they are never invented.
    """
    missing = [s for s in symbols if s not in prices.columns or prices[s].dropna().empty]
    if missing:
        raise ProviderError(f"No price returned for: {', '.join(missing)}")

    table = prices[symbols].astype(float)
    index = pd.DatetimeIndex(table.index)
    table.index = (index.tz_localize(None) if index.tz else index).normalize()
    table = table[~table.index.duplicated(keep="last")].sort_index().dropna(how="all")
    table.index.name = "date"
    table.columns.name = None
    if (table <= 0).any().any():
        raise ProviderError("Prices must be strictly positive")
    return table
