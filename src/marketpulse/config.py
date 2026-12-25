"""Instruments, markets and constants shared by the whole application."""

from dataclasses import dataclass

TRADING_DAYS = 252
RISK_FREE_RATE = 0.03
BASE = 100.0
# Confidence of VaR and ES. At 99%, one year would leave only three days in the tail.
CONFIDENCE = 0.95

# Label -> number of calendar months kept in the comparison window.
PERIODS: dict[str, int] = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12}
DEFAULT_PERIOD = "1Y"


@dataclass(frozen=True)
class Instrument:
    """A listed instrument. ``symbol`` is the Yahoo Finance identifier."""

    symbol: str
    name: str
    short: str
    bloomberg: str


@dataclass(frozen=True)
class Market:
    """A reference index and the instruments that can be compared with it."""

    key: str
    label: str
    currency: str
    index: Instrument
    instruments: tuple[Instrument, ...]
    default_pair: tuple[str, str]

    def get(self, symbol: str) -> Instrument:
        """Return the instrument or index called ``symbol``."""
        for item in (*self.instruments, self.index):
            if item.symbol == symbol:
                return item
        raise KeyError(f"{symbol} is not listed in the {self.label} market")

    @property
    def symbols(self) -> list[str]:
        """Every symbol of the market, index last."""
        return [item.symbol for item in (*self.instruments, self.index)]


MARKETS: dict[str, Market] = {
    "us": Market(
        key="us",
        label="US tech",
        currency="USD",
        index=Instrument("^IXIC", "NASDAQ Composite", "NASDAQ", "CCMP Index"),
        instruments=(
            Instrument("MSFT", "Microsoft", "MSFT", "MSFT US Equity"),
            Instrument("NVDA", "NVIDIA", "NVDA", "NVDA US Equity"),
            Instrument("AAPL", "Apple", "AAPL", "AAPL US Equity"),
            Instrument("GOOGL", "Alphabet", "GOOGL", "GOOGL US Equity"),
            Instrument("AMZN", "Amazon", "AMZN", "AMZN US Equity"),
        ),
        default_pair=("MSFT", "NVDA"),
    ),
    "fr": Market(
        key="fr",
        label="France",
        currency="EUR",
        index=Instrument("^FCHI", "CAC 40", "CAC 40", "CAC Index"),
        instruments=(
            Instrument("MC.PA", "LVMH", "LVMH", "MC FP Equity"),
            Instrument("TTE.PA", "TotalEnergies", "TTE", "TTE FP Equity"),
            Instrument("AIR.PA", "Airbus", "AIR", "AIR FP Equity"),
            Instrument("OR.PA", "L'Oréal", "OR", "OR FP Equity"),
            Instrument("SAN.PA", "Sanofi", "SAN", "SAN FP Equity"),
        ),
        default_pair=("MC.PA", "TTE.PA"),
    ),
}
DEFAULT_MARKET = "us"
