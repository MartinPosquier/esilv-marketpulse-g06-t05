"""Financial calculations. Pure functions: a table of prices in, numbers out."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from marketpulse.config import BASE, CONFIDENCE, RISK_FREE_RATE, TRADING_DAYS


@dataclass(frozen=True)
class Metrics:
    """Every indicator shown for one series. Rates are fractions: 0.05 means 5%."""

    symbol: str
    performance: float
    volatility: float
    sharpe: float
    max_drawdown: float
    beta: float
    correlation: float
    best_day: float
    worst_day: float
    days_ahead: float
    value_at_risk: float
    expected_shortfall: float


@dataclass(frozen=True)
class Quote:
    """Last close, change since the previous close, and range of closes over the period."""

    last: float
    change: float
    change_rate: float
    low: float
    high: float

    @property
    def position(self) -> float:
        """Where the last close sits in the range: 0 at the low, 1 at the high."""
        width = self.high - self.low
        return (self.last - self.low) / width if width else 0.5


def quote(closes: pd.Series) -> Quote:
    """Summarise one series the way an exchange does."""
    last, previous = float(closes.iloc[-1]), float(closes.iloc[-2])
    return Quote(
        last=last,
        change=last - previous,
        change_rate=last / previous - 1,
        low=float(closes.min()),
        high=float(closes.max()),
    )


def select_window(prices: pd.DataFrame, symbols: list[str], months: int) -> pd.DataFrame:
    """Keep ``symbols`` over the last ``months``, on days when all of them have a price.

    The first row is the last common trading day on or before the start of the period. That
    row is the reference: a one month performance compares today with one month ago.
    """
    common = prices[symbols].dropna()
    if len(common) < 3:
        raise ValueError("At least three common trading days are needed")
    start = common.index[-1] - pd.DateOffset(months=months)
    first = max(common.index.searchsorted(start, side="right") - 1, 0)
    return common.iloc[first:]


def rebase(prices: pd.DataFrame) -> pd.DataFrame:
    """Scale every series so that it starts at 100."""
    return prices / prices.iloc[0] * BASE


def daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Simple return of each day compared with the previous one."""
    return prices.pct_change().iloc[1:]


def performance(prices: pd.DataFrame) -> pd.Series:
    """Total change between the first and the last price."""
    return prices.iloc[-1] / prices.iloc[0] - 1


def volatility(returns: pd.DataFrame) -> pd.Series:
    """Standard deviation of daily returns, scaled to one year."""
    return returns.std() * np.sqrt(TRADING_DAYS)


def sharpe_ratio(returns: pd.DataFrame, risk_free: float = RISK_FREE_RATE) -> pd.Series:
    """Annualised mean return above the risk-free rate, divided by volatility.

    A series that never moves has no defined ratio, so the result is NaN.
    """
    risk = volatility(returns)
    return (returns.mean() * TRADING_DAYS - risk_free) / risk.where(risk > 1e-12)


def drawdown(prices: pd.DataFrame) -> pd.DataFrame:
    """Distance from the highest price reached so far (zero or negative)."""
    return prices / prices.cummax() - 1


def rolling_volatility(returns: pd.DataFrame, window: int = 21) -> pd.DataFrame:
    """Annualised volatility over a moving window of about one month."""
    return (returns.rolling(window).std() * np.sqrt(TRADING_DAYS)).dropna()


def rsi(closes: pd.Series, window: int = 14) -> pd.Series:
    """Relative strength index of Wilder: share of recent moves that were gains, from 0 to 100.

    The first value needs ``window`` changes and uses their plain average. Each later day then
    counts for 1/window of the average. A price that never moved is neutral: 50.
    """
    if len(closes) <= window:
        return pd.Series(dtype=float, index=closes.index[:0])
    change = closes.diff()

    def smooth(moves: pd.Series) -> pd.Series:
        kept = moves.iloc[window:].copy()
        kept.iloc[0] = moves.iloc[1 : window + 1].mean()
        return kept.ewm(alpha=1 / window, adjust=False).mean()

    gains, losses = smooth(change.clip(lower=0)), smooth(-change.clip(upper=0))
    total = gains + losses
    return (100 * gains / total.where(total > 0)).fillna(50)


def value_at_risk(returns: pd.DataFrame, confidence: float = CONFIDENCE) -> pd.Series:
    """Historical one-day VaR: the smallest observed loss x with P(loss <= x) >= confidence.

    A loss is minus a return, so 0.03 means a loss of 3%.
    """
    losses = np.quantile(-returns, confidence, axis=0, method="inverted_cdf")
    return pd.Series(losses, index=returns.columns)


def expected_shortfall(returns: pd.DataFrame, confidence: float = CONFIDENCE) -> pd.Series:
    """Average loss on the days when the loss reaches the VaR."""
    losses = -returns
    return losses[losses >= value_at_risk(returns, confidence)].mean()


def beta(returns: pd.DataFrame, index_symbol: str) -> pd.Series:
    """Sensitivity to the index: 1.2 means moves about 20% larger than the index."""
    return returns.cov()[index_symbol] / returns[index_symbol].var()


def excess_returns(returns: pd.DataFrame, index_symbol: str) -> pd.DataFrame:
    """Daily return of each instrument minus the daily return of the index."""
    return returns.drop(columns=index_symbol).sub(returns[index_symbol], axis=0)


def monthly_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Return of each calendar month. The first and last months can be partial."""
    month_ends = prices.groupby(prices.index.to_period("M")).last()
    previous = month_ends.shift(1)
    previous.iloc[0] = prices.iloc[0]
    return month_ends / previous - 1


def simulate_investment(prices: pd.DataFrame, amount: float) -> pd.Series:
    """Final value of ``amount`` invested on the first day, without fees or dividends."""
    if amount < 0:
        raise ValueError("The amount cannot be negative")
    return amount * (1 + performance(prices))


def summarise(
    prices: pd.DataFrame,
    index_symbol: str,
    risk_free: float = RISK_FREE_RATE,
    tail_returns: pd.DataFrame | None = None,
) -> dict[str, Metrics]:
    """Compute every indicator for every column of ``prices``.

    VaR and ES need many days: ``tail_returns`` lets them use a longer history.
    """
    returns = daily_returns(prices)
    tail_returns = returns if tail_returns is None else tail_returns
    table = pd.DataFrame(
        {
            "performance": performance(prices),
            "volatility": volatility(returns),
            "sharpe": sharpe_ratio(returns, risk_free),
            "max_drawdown": drawdown(prices).min(),
            "beta": beta(returns, index_symbol),
            "correlation": returns.corr()[index_symbol],
            "best_day": returns.max(),
            "worst_day": returns.min(),
            "days_ahead": returns.gt(returns[index_symbol], axis=0).mean(),
            "value_at_risk": value_at_risk(tail_returns),
            "expected_shortfall": expected_shortfall(tail_returns),
        }
    )
    return {
        symbol: Metrics(symbol=symbol, **{key: float(value) for key, value in row.items()})
        for symbol, row in table.iterrows()
    }
