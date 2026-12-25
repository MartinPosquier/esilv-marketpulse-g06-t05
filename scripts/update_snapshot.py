"""Refresh the offline snapshot with the latest Yahoo Finance prices.

Usage: python scripts/update_snapshot.py
"""

from marketpulse.config import MARKETS
from marketpulse.providers import YahooProvider
from marketpulse.providers.sample import SNAPSHOT_DIR


def main() -> None:
    SNAPSHOT_DIR.mkdir(exist_ok=True)
    for market in MARKETS.values():
        prices = YahooProvider().fetch(market).prices
        path = SNAPSHOT_DIR / f"{market.key}.csv"
        prices.round(4).to_csv(path, lineterminator="\n")
        print(f"{path.name}: {len(prices)} days, up to {prices.index[-1]:%Y-%m-%d}")


if __name__ == "__main__":
    main()
