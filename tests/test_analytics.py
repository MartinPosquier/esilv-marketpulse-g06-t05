"""Calculations checked against values that can be verified by hand."""

import math

import numpy as np
import pandas as pd
import pytest

from marketpulse import analytics


@pytest.fixture
def prices():
    index = pd.to_datetime(["2026-01-29", "2026-01-30", "2026-02-02", "2026-02-03"])
    return pd.DataFrame({"A": [50.0, 55.0, 44.0, 66.0], "IDX": [200.0, 210.0, 189.0, 220.0]}, index)


def test_rebase_starts_at_100_and_keeps_proportions(prices):
    assert analytics.rebase(prices)["A"].tolist() == pytest.approx([100, 110, 88, 132])


def test_performance(prices):
    result = analytics.performance(prices)
    assert result["A"] == pytest.approx(0.32)
    assert result["IDX"] == pytest.approx(0.10)


def test_daily_returns_drop_the_first_day(prices):
    assert analytics.daily_returns(prices)["A"].tolist() == pytest.approx([0.10, -0.20, 0.50])


def test_volatility_is_annualised():
    returns = pd.DataFrame({"A": [0.01, -0.01]})
    assert analytics.volatility(returns)["A"] == pytest.approx(math.sqrt(0.0002 * 252))


def test_sharpe_ratio():
    returns = pd.DataFrame({"A": [0.02, 0.00]})
    expected = (0.01 * 252 - 0.03) / (math.sqrt(0.0002) * math.sqrt(252))
    assert analytics.sharpe_ratio(returns, 0.03)["A"] == pytest.approx(expected)


def test_sharpe_ratio_is_undefined_without_risk():
    assert math.isnan(analytics.sharpe_ratio(pd.DataFrame({"A": [0.01] * 5}))["A"])


def test_drawdown_measures_the_fall_from_the_peak(prices):
    assert analytics.drawdown(prices)["A"].tolist() == pytest.approx([0, 0, -0.2, 0])


def test_beta_of_a_series_twice_as_volatile_is_two():
    index = np.array([0.01, -0.02, 0.03, 0.00])
    returns = pd.DataFrame({"A": 2 * index, "IDX": index})
    assert analytics.beta(returns, "IDX").tolist() == pytest.approx([2, 1])


def test_excess_returns(prices):
    returns = analytics.daily_returns(prices)
    result = analytics.excess_returns(returns, "IDX")
    assert list(result.columns) == ["A"]
    assert result["A"].iloc[0] == pytest.approx(0.05)


def test_monthly_returns_compound_to_the_total_performance(prices):
    monthly = analytics.monthly_returns(prices)
    assert monthly["A"].tolist() == pytest.approx([0.10, 0.20])
    total = (1 + monthly).prod() - 1
    pd.testing.assert_series_equal(total, analytics.performance(prices))


def test_simulated_investment(prices):
    assert analytics.simulate_investment(prices, 1000)["A"] == pytest.approx(1320)
    with pytest.raises(ValueError, match="negative"):
        analytics.simulate_investment(prices, -1)


def test_window_starts_on_the_last_day_before_the_period():
    index = pd.bdate_range("2026-01-01", "2026-03-31")
    table = pd.DataFrame({"A": range(1, len(index) + 1)}, index=index, dtype=float)
    window = analytics.select_window(table, ["A"], months=1)
    # 28 February 2026 is a Saturday, so the reference is Friday 27.
    assert window.index[0] == pd.Timestamp("2026-02-27")
    assert window.index[-1] == pd.Timestamp("2026-03-31")


def test_window_only_keeps_days_common_to_every_series():
    index = pd.bdate_range("2026-03-02", periods=6)
    table = pd.DataFrame({"A": 1.0, "B": 2.0}, index=index)
    table.iloc[2, 1] = np.nan
    assert index[2] not in analytics.select_window(table, ["A", "B"], months=1).index


def test_window_needs_enough_days():
    table = pd.DataFrame({"A": [1.0, 2.0]}, index=pd.bdate_range("2026-03-02", periods=2))
    with pytest.raises(ValueError, match="three"):
        analytics.select_window(table, ["A"], months=1)


def test_summary_of_the_index_against_itself(prices):
    index = analytics.summarise(prices, "IDX")["IDX"]
    assert index.beta == pytest.approx(1)
    assert index.correlation == pytest.approx(1)
    assert index.days_ahead == 0


def test_quote(prices):
    quote = analytics.quote(prices["A"])
    assert (quote.last, quote.low, quote.high) == (66, 44, 66)
    assert quote.change == pytest.approx(22)
    assert quote.change_rate == pytest.approx(0.5)
    assert quote.position == 1


def test_quote_of_a_flat_series_sits_in_the_middle():
    assert analytics.quote(pd.Series([5.0, 5.0])).position == 0.5


def test_rsi_by_hand():
    # Changes: +2, -1, then +3. Averages over 2 days: 1 and 0.5, then 2 and 0.25.
    result = analytics.rsi(pd.Series([10.0, 12.0, 11.0, 14.0]), window=2)
    assert result.tolist() == pytest.approx([100 / 1.5, 200 / 2.25])
    assert result.index.tolist() == [2, 3]


def test_rsi_limits():
    rising = pd.Series(np.arange(1.0, 31.0))
    assert analytics.rsi(rising).iloc[-1] == 100
    assert analytics.rsi(rising[::-1]).iloc[-1] == 0
    assert analytics.rsi(rising * 0 + 5).iloc[-1] == 50
    assert analytics.rsi(rising[:14]).empty


def test_var_and_es_by_hand():
    # Losses of 1% to 20%. At 95%, the VaR is the 19th loss, the ES averages the last two.
    returns = pd.DataFrame({"A": -np.arange(1, 21) / 100})
    assert analytics.value_at_risk(returns)["A"] == pytest.approx(0.19)
    assert analytics.expected_shortfall(returns)["A"] == pytest.approx(0.195)


def test_var_is_exceeded_at_most_5_percent_of_the_time():
    returns = pd.DataFrame(np.random.default_rng(1).normal(0, 0.02, (251, 2)), columns=["A", "B"])
    risk = analytics.value_at_risk(returns)
    assert ((-returns > risk).mean() <= 0.05).all()
    assert (analytics.expected_shortfall(returns) >= risk).all()
