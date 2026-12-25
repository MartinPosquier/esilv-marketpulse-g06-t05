"""Content of the four pages."""

import math

import pandas as pd
from dash import dcc, html

from marketpulse import analytics
from marketpulse.comparison import Comparison
from marketpulse.config import RISK_FREE_RATE, Instrument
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
    """Small coloured square that links a name to its line."""
    return html.Span(className=f"swatch swatch-{position}")


def section(title: str, note: str, *content) -> html.Section:
    """A title, a short note on the same line, a rule, then the content."""
    header = html.Div([html.H2(title), html.P(note)], className="section-title")
    return html.Section([header, *content])


def quotes(result: Comparison) -> list:
    """Last close, daily change and range of the three series."""
    return [
        _quote(i, item, analytics.quote(result.prices[item.symbol]), result.period)
        for i, item in enumerate(result.series)
    ]


def _quote(position: int, item: Instrument, data: analytics.Quote, period: str) -> html.Div:
    tone = "up" if data.change >= 0 else "down"
    change = f"{_number(data.change, '+,.2f')} ({_number(data.change_rate, '+.2%')})"
    ticker = [] if item.short == item.name else [html.Span(item.short, className="ticker")]
    return html.Div(
        [
            html.P([swatch(position), html.Strong(item.name), *ticker]),
            html.P(
                [
                    html.Span(f"{data.last:,.2f}", className="last"),
                    html.Span(change, className=f"change {tone}"),
                ]
            ),
            html.P(
                [
                    html.Span(f"{period} range"),
                    html.Span(f"{data.low:,.2f}"),
                    html.Span(
                        html.Span(style={"left": f"{data.position:.1%}"}), className="range-bar"
                    ),
                    html.Span(f"{data.high:,.2f}"),
                ],
                className="range",
            ),
        ],
        className="quote",
    )


def chart(figure, description: str) -> html.Div:
    graph = dcc.Graph(
        figure=figure,
        config={"displayModeBar": False, "responsive": True},
        style={"height": figure.layout.height},  # Nothing jumps while the chart loads.
    )
    return html.Div(graph, role="img", **{"aria-label": description})


# ---------------------------------------------------------------- Dashboard


# Label, field of Metrics, format.
INDICATORS = (
    ("Performance", "performance", "+.1%"),
    ("Annual volatility", "volatility", ".1%"),
    ("Sharpe ratio", "sharpe", ".2f"),
    ("Max drawdown", "max_drawdown", ".1%"),
    ("Beta", "beta", ".2f"),
    ("Correlation", "correlation", ".2f"),
    ("Best day", "best_day", "+.1%"),
    ("Worst day", "worst_day", "+.1%"),
    ("Days ahead of the index", "days_ahead", ".0%"),
    ("VaR 95%, one day", "value_at_risk", ".1%"),
    ("ES 95%, one day", "expected_shortfall", ".1%"),
)
KEY_DATA = INDICATORS[:5]


def dashboard(result: Comparison) -> list:
    headline, detail = result.verdict()
    symbol = CURRENCY[result.market.currency]
    start = result.prices.index[0]
    return [
        section(
            "Relative performance",
            "First day = 100",
            chart(
                figures.performance_chart(result),
                f"Base 100 line chart. {headline}. {detail} Below, RSI of each instrument, then "
                f"its daily return minus the {result.index.short}.",
            ),
            html.P(
                "RSI above 70: possibly overbought. Below 30: possibly oversold.",
                className="hint",
            ),
        ),
        html.Div(
            [
                section("Key data", f"{result.period} period", indicator_table(result, KEY_DATA)),
                section(
                    "Investment simulator",
                    f"Bought on {start:%d %b %Y}, without fees or dividends",
                    html.Div(
                        [
                            html.Label(f"Amount ({symbol})", htmlFor="amount"),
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
                        ],
                        className="amount",
                    ),
                    html.Div(id="simulation", **{"aria-live": "polite"}),
                ),
            ],
            className="grid-2",
        ),
    ]


def simulation(result: Comparison, amount: float) -> html.Div:
    symbol = CURRENCY[result.market.currency]
    final = analytics.simulate_investment(result.prices, amount)
    values = [final[item.symbol] for item in result.series]
    rows = [
        html.Tr(
            [
                html.Th("Value today", scope="row"),
                *(html.Td(f"{symbol}{value:,.0f}") for value in values),
            ]
        ),
        html.Tr(
            [
                html.Th("Gain or loss", scope="row"),
                *(_signed(f"{symbol}{abs(v - amount):,.0f}", v - amount) for v in values),
            ]
        ),
    ]
    return html.Div(
        html.Table([_header(result, "Result"), html.Tbody(rows)]), className="table-scroll"
    )


def _signed(text: str, value: float) -> html.Td:
    """A gain or a loss: the sign is written, the colour repeats it."""
    return html.Td(
        f"{'+' if value >= 0 else MINUS}{text}", className="up" if value >= 0 else "down"
    )


# ---------------------------------------------------------------- Analytics


def analytics_page(result: Comparison) -> list:
    volatility = figures.volatility_chart(result)
    return [
        html.Div(
            [
                section(
                    "Risk and return",
                    "Performance against annual volatility",
                    chart(
                        figures.risk_return_chart(result),
                        "Performance against volatility for each series. Values are in the table.",
                    ),
                ),
                section(
                    "All indicators",
                    f"Compared with the {result.index.name}. VaR and ES use one year",
                    indicator_table(result),
                ),
            ],
            className="grid-2",
        ),
        distributions(result),
        section(
            "Drawdown",
            "Distance below the highest close so far",
            chart(figures.drawdown_chart(result), "Distance from the previous peak over time."),
        ),
        section(
            "Rolling volatility",
            "Annualised, over the last 21 trading days",
            chart(volatility, "Volatility over a moving month.")
            if volatility
            else html.P(
                "This chart needs more than one month of prices. Choose 3M, 6M or 1Y.",
                className="empty",
            ),
        ),
        section(
            "Monthly returns",
            "First and last months can be partial",
            monthly_table(result),
        ),
    ]


def distributions(result: Comparison) -> html.Section:
    """How often each daily return happened, with VaR and ES."""
    days = len(result.year_returns())
    charts = []
    for i, item in enumerate((result.first, result.second)):
        metrics = result.metrics[item.symbol]
        numbers = f"VaR {metrics.value_at_risk:.1%}, ES {metrics.expected_shortfall:.1%}"
        charts.append(
            html.Div(
                [
                    html.H3([swatch(i), item.name]),
                    chart(
                        figures.distribution_chart(result, item),
                        f"Distribution of the daily returns of {item.name}. {numbers}.",
                    ),
                ]
            )
        )
    return section(
        "Distribution of daily returns",
        f"{days} days, one year for every period",
        html.Div(charts, className="grid-2"),
        html.P(
            "VaR 95%: loss reached on about 1 day in 20. ES 95%: average loss on those days, in "
            "red. Dashed curve: normal law with the same mean and standard deviation. The first "
            "and last bars also hold the days beyond the scale.",
            className="hint",
        ),
    )


def _header(result: Comparison, first: str) -> html.Thead:
    names = [html.Th([swatch(i), item.short], scope="col") for i, item in enumerate(result.series)]
    return html.Thead(html.Tr([html.Th(first, scope="col"), *names]))


def indicator_table(result: Comparison, indicators: tuple = INDICATORS) -> html.Div:
    body = []
    for label, field, pattern in indicators:
        cells = []
        for item in result.series:
            value = getattr(result.metrics[item.symbol], field)
            if field == "performance":
                cells.append(_signed(format(abs(value), ".1%"), value))
            elif field == "days_ahead" and item == result.index:
                cells.append(html.Td("\u2013"))
            else:
                cells.append(html.Td(_number(value, pattern)))
        body.append(html.Tr([html.Th(label, scope="row"), *cells]))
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
            strength = f"{abs(value) / limit * 45:.0f}%"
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
                section(
                    "Source",
                    "Daily closes, dividends not included",
                    html.Dl(
                        [
                            html.Div([html.Dt(k), html.Dd(v)], className="metric-row")
                            for k, v in facts
                        ],
                        className="metric",
                    ),
                ),
                section(
                    "Identifiers",
                    "Bloomberg codes are for reference only",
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
        section(
            "Closing prices",
            "Most recent day first",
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
        ("RSI", "average gain ÷ (average gain + average loss) × 100, smoothed over 14 days"),
        (
            "VaR 95%",
            "smallest loss not exceeded on at least 95% of the days, over one year",
        ),
        ("ES 95%", "average loss on the days when the loss reaches the VaR"),
        ("Beta", "covariance with the index ÷ variance of the index"),
    ]
    return [
        section(
            "The question",
            "What the application answers",
            html.P(
                "Did these two stocks do better than their market, and at what risk? "
                "MarketPulse compares two instruments with one reference index over up to one "
                "year. All three are measured on the same trading days, so a holiday in one "
                "market cannot distort the result."
            ),
        ),
        section(
            "How each number is computed",
            "252 trading days in a year",
            html.Dl(
                [html.Div([html.Dt(k), html.Dd(v)], className="formula") for k, v in method],
                className="formulas",
            ),
        ),
        html.Div(
            [
                section(
                    "Keep in mind",
                    "What these numbers do not say",
                    html.Ul(
                        [
                            html.Li("VaR is a threshold, not the largest possible loss."),
                            html.Li("Past performance says nothing certain about the future."),
                            html.Li("Dividends, fees and taxes are left out."),
                            html.Li("Over one month, volatility and Sharpe ratio are fragile."),
                            html.Li("This is a school project, not investment advice."),
                        ]
                    ),
                ),
                section(
                    "Team G06 - T05",
                    "ESILV, Python, Git and Linux",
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
