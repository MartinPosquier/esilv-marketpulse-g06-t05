"""Market data providers. Each one returns the same table of closing prices."""

from marketpulse.providers.base import PriceHistory, PriceProvider, ProviderError
from marketpulse.providers.sample import SampleProvider
from marketpulse.providers.yahoo import YahooProvider

__all__ = ["PriceHistory", "PriceProvider", "ProviderError", "SampleProvider", "YahooProvider"]
