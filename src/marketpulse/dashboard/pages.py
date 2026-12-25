"""Content of the four pages."""

import math

import pandas as pd
from dash import dcc, html

from marketpulse import analytics
from marketpulse.comparison import Comparison
from marketpulse.config import RISK_FREE_RATE
from marketpulse.dashboard import figures

CURRENCY = {"USD": "$", "EUR": "€"}
MINUS = "\u2212"


def percent(value: float, *, signed: bool = False) -> str:
    return _number(value, "+.1%" if signed else ".1%")


def _number(value: float, pattern: str = ".2f") -> str:
    if math.isnan(value):
        return "n/a"
    return format(value, pattern).replace("-", MINUS)


def swatch(position: int) -> html.Span:
    """Small coloured dash that links a name to its line."""
    return html.Span(className=f"swatch swatch-{position}")


def panel(title: str, hint: str, *content) -> html.Section:
    return html.Section(
        [html.H2(title), html.P(hint, className="hint"), *content],
        className="panel",
    )


def chart(figure, description: str) -> html.Div:
    graph = dcc.Graph(
        figure=figure,
        config={"displayModeBar": False, "responsive": True},
        style={"height": figure.layout.height},  # Nothing jumps while the chart loads.
    )
    return html.Div(graph, role="img", **{"aria-label": description})


# ---------------------------------------------------------------- Dashboard


def metric_card(result: Comparison, title: str, hint: str, field: str, formatter) -> html.Section:
    rows = [
        html.Div(
            [
                html.Dt([swatch(i), item.short]),
                html.Dd(formatter(getattr(result.metrics[item.symbol], field))),
            ],
            className="metric-row",
        )
        for i, item in enumerate(result.series)
    ]
    return panel(title, hint, html.Dl(rows, className="metric"))


def dashboard(result: Comparison) -> list:
    headline, detail = result.verdict()
    _, limit = figures.pulse_data(result)
    return [
        panel(
            "Performance comparison",
            "Every line starts at 100, so the height is the gain or loss since the first day.",
            chart(figures.performance_chart(result), f"Base 100 line chart. {headline}. {detail}"),
            html.H2("Daily pulse", className="second-title"),
            html.P(
                "Each bar is one day's return minus the index. Up means the stock beat it. "
                f"Bars are cut at {limit} points: hover to read the exact value.",
                className="hint",
            ),
            chart(
                figures.pulse_chart(result),
                f"Daily return of {result.first.short} and {result.second.short} "
                f"minus the {result.index.short}.",
            ),
        ),
        html.Div(
            [
                metric_card(
                    result,
                    "Performance",
                    "Price change over the period",
                    "performance",
                    lambda v: percent(v, signed=True),
                ),
                metric_card(
                    result,
                    "Annual volatility",
                    "How strongly the price swings",
                    "volatility",
                    percent,
                ),
                metric_card(
                    result,
                    "Sharpe ratio",
                    f"Return per unit of risk, above a {RISK_FREE_RATE:.0%} safe rate",
                    "sharpe",
                    _number,
                ),
            ],
            className="grid-3",
        ),
        html.Section(
            [
                html.Div(
                    [
                        html.H2(
                            html.Label(
                                f"If you had invested ({CURRENCY[result.market.currency]})",
                                htmlFor="amount",
                            )
                        ),
                        html.P(
                            "On the first day of the period, before fees and dividends.",
                            className="hint",
                        ),
                    ]
                ),
                dcc.Input(
                    id="amount",
                    type="number",
                    min=1,
                    max=1_000_000_000,
                    step=1,
                    value=1000,
                    persistence=True,
                    persistence_type="session",
                ),
                html.Div(id="simulation", className="simulation", **{"aria-live": "polite"}),
            ],
            className="panel simulator",
        ),
    ]


def simulation(result: Comparison, amount: float) -> list:
    symbol = CURRENCY[result.market.currency]
    final = analytics.simulate_investment(result.prices, amount)
    return [
        html.Div(
            [swatch(i), html.Span(item.short), html.Strong(f"{symbol}{final[item.symbol]:,.0f}")]
        )
        for i, item in enumerate(result.series)
    ]


# ---------------------------------------------------------------- Analytics


def analytics_page(result: Comparison) -> list:
    volatility = figures.volatility_chart(result)
    return [
        html.Div(
            [
                panel(
                    "Risk and return",
                    "Higher is a better return. Further right is a rougher ride.",
                    chart(
                        figures.risk_return_chart(result),
                        "Performance against volatility for each series. Values are in the table.",
                    ),
                ),
                panel(
                    "All indicators",
                    f"Compared with the {result.index.name}.",
                    indicator_table(result),
                ),
            ],
            className="grid-2",
        ),
        panel(
            "Drawdown",
            "How far each price is below its highest level so far.",
            chart(figures.drawdown_chart(result), "Distance from the previous peak over time."),
        ),
        panel(
            "Rolling volatility",
            "Annual volatility measured over the last 21 trading days.",
            chart(volatility, "Volatility over a moving month.")
            if volatility
            else html.P(
                "This chart needs more than one month of prices. Choose 3M, 6M or 1Y.",
                className="empty",
            ),
        ),
        panel(
            "Monthly returns",
            "The first and last months may cover only a few days.",
            monthly_table(result),
        ),
    ]


def _header(result: Comparison, first: str) -> html.Thead:
    names = [html.Th([swatch(i), item.short], scope="col") for i, item in enumerate(result.series)]
    return html.Thead(html.Tr([html.Th(first, scope="col"), *names]))


def indicator_table(result: Comparison) -> html.Div:
    rows = [
        ("Performance", "performance", lambda v: percent(v, signed=True)),
        ("Annual volatility", "volatility", percent),
        ("Sharpe ratio", "sharpe", _number),
        ("Max drawdown", "max_drawdown", percent),
        ("Beta", "beta", _number),
        ("Correlation", "correlation", _number),
        ("Best day", "best_day", lambda v: percent(v, signed=True)),
        ("Worst day", "worst_day", lambda v: percent(v, signed=True)),
        ("Days ahead of the index", "days_ahead", lambda v: f"{v:.0%}"),
    ]
    body = []
    for label, field, formatter in rows:
        cells = [
            "\u2013"
            if field == "days_ahead" and item == result.index
            else formatter(getattr(result.metrics[item.symbol], field))
            for item in result.series
        ]
        body.append(html.Tr([html.Th(label, scope="row"), *map(html.Td, cells)]))
    table = html.Table([_header(result, "Indicator"), html.Tbody(body)])
    return html.Div(table, className="table-scroll")


def monthly_table(result: Comparison) -> html.Div:
    monthly = analytics.monthly_returns(result.prices)
    limit = monthly.abs().max().max() or 1
    body = []
    for month, row in monthly.iloc[::-1].iterrows():
        cells = []
        for item in result.series:
            value = row[item.symbol]
            tone = "gain" if value >= 0 else "loss"
            strength = f"{abs(value) / limit * 60:.0f}%"
            cells.append(
                html.Td(
                    percent(value, signed=True),
                    className=f"heat {tone}",
                    style={"--strength": strength},
                )
            )
        body.append(html.Tr([html.Th(month.strftime("%b %Y"), scope="row"), *cells]))
    table = html.Table([_header(result, "Month"), html.Tbody(body)])
    return html.Div(table, className="table-scroll")


# ---------------------------------------------------------------- Data


def data_page(result: Comparison) -> list:
    history, prices = result.history, result.prices
    raw = history.prices.loc[prices.index[0] : prices.index[-1], prices.columns]
    skipped = len(raw.dropna(how="all")) - len(prices)
    facts = [
        ("Source", history.source),
        (
            "Retrieved" if history.is_live else "Saved prices up to",
            f"{history.retrieved_at:%d %b %Y, %H:%M}"
            if history.is_live
            else f"{history.retrieved_at:%d %b %Y}",
        ),
        ("Period", f"{prices.index[0]:%d %b %Y} to {prices.index[-1]:%d %b %Y}"),
        ("Days compared", str(len(prices))),
        ("Days left out", f"{skipped} (a price was missing)" if skipped else "None"),
        ("Currency", f"{result.market.currency}, index in points"),
    ]
    codes = [
        html.Tr(
            [
                html.Th([swatch(i), item.name], scope="row"),
                html.Td(item.symbol),
                html.Td(item.bloomberg),
            ]
        )
        for i, item in enumerate(result.series)
    ]
    return [
        html.Div(
            [
                panel(
                    "Where the prices come from",
                    "Daily closes, without reinvested dividends.",
                    html.Dl(
                        [
                            html.Div([html.Dt(k), html.Dd(v)], className="metric-row")
                            for k, v in facts
                        ],
                        className="metric",
                    ),
                ),
                panel(
                    "Identifiers",
                    "Bloomberg codes are listed for reference. The app reads Yahoo Finance only.",
                    html.Div(
                        html.Table(
                            [
                                html.Thead(
                                    html.Tr(
                                        [
                                            html.Th(name, scope="col")
                                            for name in ("Name", "Yahoo", "Bloomberg")
                                        ]
                                    )
                                ),
                                html.Tbody(codes),
                            ],
                            className="text-table",
                        ),
                        className="table-scroll",
                    ),
                ),
            ],
            className="grid-2",
        ),
        panel(
            "Closing prices",
            "Most recent day first.",
            html.Button("Download CSV", id="download-button", className="button", n_clicks=0),
            price_table(result),
        ),
    ]


def price_table(result: Comparison) -> html.Div:
    body = [
        html.Tr(
            [
                html.Th(f"{day:%d %b %Y}", scope="row"),
                *(html.Td(f"{row[item.symbol]:,.2f}") for item in result.series),
            ]
        )
        for day, row in result.prices.iloc[::-1].iterrows()
    ]
    table = html.Table([_header(result, "Date"), html.Tbody(body)])
    return html.Div(table, className="table-scroll tall", tabIndex="0")


def export(result: Comparison) -> pd.DataFrame:
    """Prices and base 100 values, with readable column names."""
    names = {item.symbol: item.short for item in result.series}
    prices = result.prices.rename(columns=names)
    return prices.join(analytics.rebase(prices).round(2).add_suffix(" (base 100)"))


# ---------------------------------------------------------------- About


def about() -> list:
    method = [
        ("Base 100", "price ÷ first price × 100"),
        ("Performance", "last price ÷ first price − 1"),
        ("Annual volatility", "standard deviation of daily returns × √252"),
        (
            "Sharpe ratio",
            f"(mean daily return × 252 − {RISK_FREE_RATE:.0%}) ÷ annual volatility",
        ),
        ("Drawdown", "price ÷ highest price so far − 1"),
        ("Beta", "covariance with the index ÷ variance of the index"),
    ]
    return [
        panel(
            "The question",
            "Did these two stocks do better than their market, and at what risk?",
            html.P(
                "MarketPulse compares two instruments with one reference index over up to one "
                "year. All three are measured on the same trading days, so a holiday in one "
                "market cannot distort the result."
            ),
        ),
        panel(
            "How each number is computed",
            "252 is the usual number of trading days in a year.",
            html.Dl(
                [html.Div([html.Dt(k), html.Dd(v)], className="formula") for k, v in method],
                className="formulas",
            ),
        ),
        html.Div(
            [
                panel(
                    "Keep in mind",
                    "What these numbers do not say.",
                    html.Ul(
                        [
                            html.Li("Past performance says nothing certain about the future."),
                            html.Li("Dividends, fees and taxes are left out."),
                            html.Li("Over one month, volatility and Sharpe ratio are fragile."),
                            html.Li("This is a school project, not investment advice."),
                        ]
                    ),
                ),
                panel(
                    "Team G06 - T05",
                    "ESILV, Python, Git and Linux module.",
                    html.Ul(
                        [
                            html.Li(name)
                            for name in (
                                "Benjamin Pecoraro",
                                "Hugo Pinheiro",
                                "Martin Pasquier",
                                "Sarah Percio",
                            )
                        ]
                    ),
                ),
            ],
            className="grid-2",
        ),
    ]
