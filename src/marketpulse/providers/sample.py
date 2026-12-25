"""Offline provider: a snapshot of real Yahoo Finance prices stored in the package."""

from pathlib import Path

import pandas as pd

from marketpulse.config import Market
from marketpulse.providers.base import PriceHistory, ProviderError, normalise

SNAPSHOT_DIR = Path(__file__).parent.parent / "data"


class SampleProvider:
    """Read the committed snapshot. Refresh it with ``scripts/update_snapshot.py``."""

    def __init__(self, directory: Path = SNAPSHOT_DIR) -> None:
        self.directory = directory

    def fetch(self, market: Market) -> PriceHistory:
        path = self.directory / f"{market.key}.csv"
        if not path.exists():
            raise ProviderError(f"No offline snapshot for the {market.label} market")
        raw = pd.read_csv(path, index_col="date", parse_dates=["date"])
        prices = normalise(raw, market.symbols)
        return PriceHistory(
            prices=prices,
            source="Offline snapshot of Yahoo Finance",
            retrieved_at=prices.index[-1].to_pydatetime(),
            is_live=False,
        )
