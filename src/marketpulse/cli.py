"""Command line: ``marketpulse serve`` and ``marketpulse report``."""

import argparse
import os
import sys

from marketpulse import __version__
from marketpulse.comparison import Comparison, compare
from marketpulse.config import DEFAULT_MARKET, DEFAULT_PERIOD, MARKETS, PERIODS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="marketpulse", description="Compare two instruments with their reference index."
    )
    parser.add_argument("--version", action="version", version=f"MarketPulse {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    serve = commands.add_parser("serve", help="start the dashboard")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8050)
    serve.add_argument("--debug", action="store_true", help="reload when the code changes")

    report = commands.add_parser("report", help="print the comparison in the terminal")
    report.add_argument("--market", choices=MARKETS, default=DEFAULT_MARKET)
    report.add_argument("--period", choices=PERIODS, default=DEFAULT_PERIOD)
    report.add_argument(
        "--pair", nargs=2, metavar=("A", "B"), help="two symbols, for example: --pair AAPL NVDA"
    )
    report.add_argument("--csv", metavar="FILE", help="also save the aligned prices")

    for command in (serve, report):
        command.add_argument(
            "--offline", action="store_true", help="use the saved snapshot instead of Yahoo"
        )
    return parser


def format_report(result: Comparison) -> str:
    """Lay out the comparison as plain text."""
    headline, detail = result.verdict()
    names = [item.short for item in result.series]
    rows = [
        ("Performance", "performance", "{:+.1%}"),
        ("Annual volatility", "volatility", "{:.1%}"),
        ("Sharpe ratio", "sharpe", "{:.2f}"),
        ("Max drawdown", "max_drawdown", "{:.1%}"),
        ("Beta", "beta", "{:.2f}"),
        ("Correlation", "correlation", "{:.2f}"),
        ("VaR 95%, 1 day", "value_at_risk", "{:.1%}"),
        ("ES 95%, 1 day", "expected_shortfall", "{:.1%}"),
    ]
    lines = [headline, detail, "", " " * 20 + "".join(f"{name:>12}" for name in names)]
    for label, field, pattern in rows:
        values = [
            pattern.format(getattr(result.metrics[item.symbol], field)) for item in result.series
        ]
        lines.append(f"{label:<20}" + "".join(f"{value:>12}" for value in values))
    start, end = result.prices.index[0], result.prices.index[-1]
    lines += ["", "VaR and ES are losses, measured over one year for every period."]
    lines += [f"{result.history.source}, {start:%d %b %Y} to {end:%d %b %Y}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.offline:
        os.environ["MARKETPULSE_OFFLINE"] = "1"

    if args.command == "serve":
        from marketpulse.dashboard.app import create_app  # Dash is slow to import

        create_app().run(host=args.host, port=args.port, debug=args.debug)
        return 0

    pair = args.pair or MARKETS[args.market].default_pair
    try:
        result = compare(args.market, *pair, args.period)
        print(format_report(result))
        if args.csv:
            result.prices.to_csv(args.csv)
            print(f"Prices saved to {args.csv}")
    except (KeyError, ValueError, RuntimeError, OSError) as error:
        print(f"marketpulse: {error.args[0] if error.args else error}", file=sys.stderr)
        return 1
    return 0
