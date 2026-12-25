"""Yahoo Finance provider."""

from datetime import datetime

import pandas as pd
import yfinance as yf

from marketpulse.config import Market
from marketpulse.providers.base import PriceHistory, ProviderError, normalise

# A few extra days, so that a price exists on or before the same day last year.
MARGIN_DAYS = 10


class YahooProvider:
    """Download one year of daily closes.

    ``auto_adjust=False`` keeps prices without reinvested dividends. The NASDAQ Composite
    and the CAC 40 are price indices too, so both sides are measured the same way.
    """

    def fetch(self, market: Market) -> PriceHistory:
        start = pd.Timestamp.today().normalize() - pd.DateOffset(years=1, days=MARGIN_DAYS)
        try:
            raw = yf.download(
                market.symbols,
                start=start,
                interval="1d",
                auto_adjust=False,
                progress=False,
                timeout=15,
                threads=False,  # Parallel downloads randomly lose symbols and are slower.
            )
        except Exception as error:  # yfinance raises many unrelated types
            raise ProviderError(f"Yahoo Finance is unreachable: {error}") from error
        if raw is None or raw.empty:
            raise ProviderError("Yahoo Finance returned no data")
        return PriceHistory(
            prices=normalise(raw["Close"], market.symbols),
            source="Yahoo Finance",
            retrieved_at=datetime.now(),
            is_live=True,
        )
