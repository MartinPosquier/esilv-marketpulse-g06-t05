"""One comparison, computed once and shown by both the dashboard and the terminal."""

from dataclasses import dataclass

import pandas as pd

from marketpulse import analytics
from marketpulse.config import MARKETS, PERIODS, Instrument, Market
from marketpulse.loader import load_prices
from marketpulse.providers import PriceHistory

PERIOD_WORDS = {"1M": "one month", "3M": "three months", "6M": "six months", "1Y": "one year"}
VERBS = {1: ("beats", "beat"), -1: ("trails", "trail"), 0: ("matches", "match")}


@dataclass(frozen=True)
class Comparison:
    """Two instruments and their reference index over one period."""

    market: Market
    first: Instrument
    second: Instrument
    period: str
    history: PriceHistory
    prices: pd.DataFrame
    metrics: dict[str, analytics.Metrics]

    @property
    def index(self) -> Instrument:
        return self.market.index

    @property
    def series(self) -> tuple[Instrument, Instrument, Instrument]:
        """Instrument A, instrument B, then the index."""
        return self.first, self.second, self.index

    def year_returns(self) -> pd.DataFrame:
        """Daily returns over one year, whatever the period: VaR and ES need many days."""
        return _year_returns(self.history.prices, [item.symbol for item in self.series])

    def rsi(self) -> pd.DataFrame:
        """RSI of the two instruments on the days of the period.

        It is computed on every price loaded, so a short period has values from its first day.
        """
        closes = self.history.prices
        table = {i.symbol: analytics.rsi(closes[i.symbol].dropna()) for i in self.series[:2]}
        return pd.DataFrame(table).reindex(self.prices.index)

    def gap(self, symbol: str) -> float:
        """Performance minus the performance of the index, in percentage points."""
        points = self.metrics[symbol].performance - self.metrics[self.index.symbol].performance
        return round(points * 100, 1) + 0.0  # + 0.0 turns -0.0 into 0.0

    def verdict(self) -> tuple[str, str]:
        """Answer the question of the project in one headline and one sentence."""
        gaps = {item.short: self.gap(item.symbol) for item in (self.first, self.second)}
        (a, gap_a), (b, gap_b) = gaps.items()
        sign_a, sign_b = _sign(gap_a), _sign(gap_b)
        index = self.index.short
        if sign_a == sign_b:
            headline = f"{a} and {b} both {VERBS[sign_a][1]} the {index}"
        else:
            headline = f"{a} {VERBS[sign_a][0]} the {index}, {b} {VERBS[sign_b][0]} it"
        detail = (
            f"Over {PERIOD_WORDS[self.period]}, {a} is {_distance(gap_a, ' the index')} "
            f"and {b} is {_distance(gap_b)}."
        )
        return headline, detail


def _year_returns(prices: pd.DataFrame, symbols: list[str]) -> pd.DataFrame:
    return analytics.daily_returns(analytics.select_window(prices, symbols, PERIODS["1Y"]))


def _sign(value: float) -> int:
    return (value > 0) - (value < 0)


def _distance(gap: float, reference: str = "") -> str:
    if gap == 0:
        return f"level with{reference or ' it'}"
    return f"{abs(gap):.1f} points {'ahead of' if gap > 0 else 'behind'}{reference or ' it'}"


def compare(
    market_key: str, first: str, second: str, period: str, *, refresh: bool = False
) -> Comparison:
    """Load prices, align them on common days and compute every indicator."""
    if first == second:
        raise ValueError("Choose two different instruments")
    if period not in PERIODS:
        raise ValueError(f"Unknown period {period!r}. Choose one of {', '.join(PERIODS)}")
    market = MARKETS[market_key]
    a, b = market.get(first), market.get(second)
    if market.index in (a, b):
        raise ValueError("The index is already the reference. Choose two instruments")

    history = load_prices(market, refresh=refresh)
    symbols = [first, second, market.index.symbol]
    prices = analytics.select_window(history.prices, symbols, PERIODS[period])
    return Comparison(
        market=market,
        first=a,
        second=b,
        period=period,
        history=history,
        prices=prices,
        metrics=analytics.summarise(
            prices, market.index.symbol, tail_returns=_year_returns(history.prices, symbols)
        ),
    )
