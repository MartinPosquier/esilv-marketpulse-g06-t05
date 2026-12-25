"""Layout, callbacks and creation of the Dash application."""

from dash import Dash, Input, Output, State, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate

from marketpulse.comparison import Comparison, compare
from marketpulse.config import DEFAULT_MARKET, DEFAULT_PERIOD, MARKETS, PERIODS
from marketpulse.dashboard import pages

PAGES = {"/": "Dashboard", "/analytics": "Analytics", "/data": "Data", "/about": "About"}
SELECTION = ("market", "first", "second", "period")


def layout() -> html.Div:
    market = MARKETS[DEFAULT_MARKET]
    first, second = market.default_pair
    return html.Div(
        [
            dcc.Location(id="url"),
            dcc.Download(id="download"),
            html.Header(
                [
                    dcc.Link(
                        [html.Img(src="/assets/logo.svg", alt="", width=32), "MarketPulse"],
                        href="/",
                        className="brand",
                    ),
                    html.Nav(id="nav", **{"aria-label": "Pages"}),
                ]
            ),
            html.Main(
                [
                    html.Div(
                        [
                            html.Div(
                                [html.H1(id="headline"), html.P(id="detail")],
                                className="title",
                                **{"aria-live": "polite"},
                            ),
                            html.Div(
                                [
                                    field(
                                        "Market",
                                        dcc.Dropdown(
                                            id="market",
                                            options=[
                                                {
                                                    "label": f"{m.label}, vs {m.index.short}",
                                                    "value": m.key,
                                                }
                                                for m in MARKETS.values()
                                            ],
                                            value=market.key,
                                            clearable=False,
                                            searchable=False,
                                        ),
                                    ),
                                    field(
                                        [pages.swatch(0), "Instrument A"],
                                        dcc.Dropdown(
                                            id="first",
                                            # Dash clears a value missing from the options,
                                            # so both must be there from the start.
                                            options=instrument_options(market.key, taken=second),
                                            value=first,
                                            clearable=False,
                                        ),
                                    ),
                                    field(
                                        [pages.swatch(1), "Instrument B"],
                                        dcc.Dropdown(
                                            id="second",
                                            options=instrument_options(market.key, taken=first),
                                            value=second,
                                            clearable=False,
                                        ),
                                    ),
                                ],
                                id="controls",
                                className="controls",
                            ),
                        ],
                        className="heading",
                    ),
                    html.Div(id="notice"),
                    html.Div(id="quotes", className="quotes"),
                    html.Div(
                        [
                            dcc.RadioItems(
                                id="period",
                                options=list(PERIODS),
                                value=DEFAULT_PERIOD,
                                className="segmented",
                                inline=True,
                            ),
                            html.Button("Refresh prices", id="refresh", className="button"),
                        ],
                        id="toolbar",
                        className="toolbar",
                    ),
                    dcc.Loading(
                        html.Div(id="page", className="page"),
                        type="dot",
                        color="#0B66C3",
                        delay_show=400,
                        overlay_style={"visibility": "visible", "opacity": 0.5},
                    ),
                ]
            ),
            html.Footer(id="footer"),
        ],
        className="shell",
    )


def field(label, control) -> html.Div:
    return html.Div([html.Label(label, htmlFor=control.id), control], className="field")


def instrument_options(market_key: str, taken: str) -> list[dict]:
    """Instruments of the market. The one already chosen on the other side is disabled."""
    return [
        {
            "label": item.name if item.short == item.name else f"{item.name} ({item.short})",
            "value": item.symbol,
            "disabled": item.symbol == taken,
        }
        for item in MARKETS[market_key].instruments
    ]


def is_valid(market_key: str, first: str | None, second: str | None) -> bool:
    """False for a moment after a market change, or when both sides are the same."""
    symbols = {item.symbol for item in MARKETS[market_key].instruments}
    return first != second and {first, second} <= symbols


def navigation(path: str) -> list:
    return [
        dcc.Link(name, href=href, className="nav-link active" if href == path else "nav-link")
        for href, name in PAGES.items()
    ]


def notice(result: Comparison):
    if result.history.is_live:
        return None
    return html.P(
        f"Showing saved prices up to {result.history.retrieved_at:%d %b %Y}, because "
        "Yahoo Finance was not used or did not answer. Use Refresh prices to try again.",
        className="notice",
        role="status",
    )


def footer(result: Comparison) -> str:
    start, end = result.prices.index[0], result.prices.index[-1]
    return (
        f"{result.history.source}, daily closes, {start:%d %b %Y} to {end:%d %b %Y}. "
        "For learning, not investment advice."
    )


def register_callbacks(app: Dash) -> None:
    selection = [Input(name, "value") for name in SELECTION]
    selected = [State(name, "value") for name in SELECTION]

    @app.callback(
        Output("first", "options"),
        Output("second", "options"),
        Output("first", "value"),
        Output("second", "value"),
        Input("market", "value"),
        Input("first", "value"),
        Input("second", "value"),
    )
    def update_instruments(market, first, second):
        values = (no_update, no_update)
        if not is_valid(market, first, second):
            values = first, second = MARKETS[market].default_pair
        return instrument_options(market, second), instrument_options(market, first), *values

    @app.callback(
        Output("nav", "children"),
        Output("headline", "children"),
        Output("detail", "children"),
        Output("controls", "hidden"),
        Output("toolbar", "hidden"),
        Output("notice", "children"),
        Output("quotes", "children"),
        Output("page", "children"),
        Output("footer", "children"),
        Input("url", "pathname"),
        *selection,
        Input("refresh", "n_clicks"),
    )
    def show_page(path, market, first, second, period, _clicks):
        path = path if path in PAGES else "/"
        if path == "/about":
            detail = "Method, limits and team"
            return (
                navigation(path),
                "About MarketPulse",
                detail,
                True,
                True,
                None,
                [],
                pages.about(),
                "",
            )

        if not is_valid(market, first, second):
            raise PreventUpdate  # update_instruments is about to send a valid pair.
        result = compare(market, first, second, period, refresh=ctx.triggered_id == "refresh")
        title, content = {
            "/": (
                f"{result.first.name} and {result.second.name} vs {result.index.name}",
                pages.dashboard,
            ),
            "/analytics": ("Performance and risk", pages.analytics_page),
            "/data": ("Prices and sources", pages.data_page),
        }[path]
        _, detail = result.verdict()
        return (
            navigation(path),
            title,
            detail,
            False,
            False,
            notice(result),
            pages.quotes(result),
            content(result),
            footer(result),
        )

    @app.callback(Output("simulation", "children"), Input("amount", "value"), *selected)
    def update_simulation(amount, *choice):
        if not is_valid(*choice[:3]):
            raise PreventUpdate
        if not amount or amount < 0:
            return html.Span("Enter an amount above 0.", className="hint")
        return pages.simulation(compare(*choice), amount)

    @app.callback(
        Output("download", "data"),
        Input("download-button", "n_clicks"),
        *selected,
        prevent_initial_call=True,
    )
    def download(clicks, *choice):
        if not clicks or not is_valid(*choice[:3]):
            raise PreventUpdate
        result = compare(*choice)
        name = f"marketpulse_{result.first.short}_{result.second.short}_{result.period}.csv"
        return dcc.send_data_frame(pages.export(result).to_csv, name.lower())


def create_app() -> Dash:
    """Build the application. ``create_app().server`` is the WSGI entry point."""
    app = Dash(
        __name__,
        title="MarketPulse",
        update_title=None,
        suppress_callback_exceptions=True,  # Some components only exist on one page.
        meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
    )
    app.index_string = app.index_string.replace("<html>", '<html lang="en">').replace(
        "{%favicon%}", '<link rel="icon" type="image/svg+xml" href="/assets/logo.svg">'
    )
    app.layout = layout
    register_callbacks(app)
    return app
