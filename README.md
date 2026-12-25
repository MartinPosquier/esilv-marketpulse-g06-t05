<p align="center"><img src="src/marketpulse/dashboard/assets/logo.svg" width="72" alt=""></p>
<h1 align="center">MarketPulse V2.0</h1>
<p align="center">Did these two stocks do better than their market, and at what risk?</p>
<p align="center">
  <a href="https://github.com/MartinPosquier/esilv-marketpulse-g06-t05/actions/workflows/ci.yml"><img src="https://github.com/MartinPosquier/esilv-marketpulse-g06-t05/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://github.com/MartinPosquier/esilv-marketpulse-g06-t05/releases"><img src="https://img.shields.io/github/v/release/MartinPosquier/esilv-marketpulse-g06-t05?color=0C1C2E" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Python-3.12%2B-0B66C3" alt="Python 3.12 or newer">
</p>

![MarketPulse dashboard](docs/images/dashboard.png)

MarketPulse compares two instruments with one reference index over one year of daily prices.
It is the final project of the ESILV Python, Git and Linux module, by team **G06 - T05**:
Benjamin Pecoraro, Hugo Pinheiro, Martin Pasquier and Sarah Percio.

| Market | Default instruments | Reference index | Also available |
|---|---|---|---|
| US tech | Microsoft, NVIDIA | NASDAQ Composite | Apple, Alphabet, Amazon |
| France | LVMH, TotalEnergies | CAC 40 | Airbus, L'Oréal, Sanofi |

## Setup

You need Python 3.12 or newer.

**Linux and macOS**

```bash
git clone https://github.com/MartinPosquier/esilv-marketpulse-g06-t05.git
cd esilv-marketpulse-g06-t05
make setup
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/MartinPosquier/esilv-marketpulse-g06-t05.git
cd esilv-marketpulse-g06-t05
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -e ".[dev]"
```

## Run

| | Linux and macOS | Windows |
|---|---|---|
| Dashboard | `make run` | `.venv\Scripts\marketpulse serve` |
| Terminal report | `make report` | `.venv\Scripts\marketpulse report` |

The dashboard opens on <http://127.0.0.1:8050>. Stop it with `Ctrl+C`.

**Without Internet**, add `--offline` to use the prices saved in the repository. If Yahoo Finance
does not answer, MarketPulse switches to them by itself and says so on screen.

## Use

- **Dashboard**: last close and daily change, base 100 chart with the RSI and the daily gap to the
  index, key data, and what an amount invested on the first day would be worth.
- **Analytics**: risk against return, distribution of daily returns with VaR and ES, drawdown,
  beta, correlation, rolling volatility, monthly returns.
- **Data**: where the prices come from, every closing price, CSV download.
- **About**: the formulas and their limits.

The same comparison in a terminal:

```console
$ marketpulse report --market fr --period 6M --csv prices.csv
$ marketpulse report --pair AAPL GOOGL
```

<details>
<summary>More screenshots</summary>

![Analytics page](docs/images/analytics.png)
![Data page](docs/images/data.png)
</details>

## How it works

```mermaid
flowchart LR
    Y[Yahoo Finance] --> L[loader.py]
    S[Offline snapshot] -.->|if Yahoo fails| L
    L --> C[comparison.py]
    A[analytics.py] --> C
    C --> D[Dash dashboard]
    C --> T[Terminal report]
```

| Path | Role |
|---|---|
| `src/marketpulse/config.py` | Markets, instruments, constants |
| `src/marketpulse/providers/` | Yahoo Finance and the offline snapshot, same output format |
| `src/marketpulse/loader.py` | Cache, then Yahoo, then snapshot |
| `src/marketpulse/analytics.py` | Every formula, as pure functions |
| `src/marketpulse/comparison.py` | One comparison, shared by the dashboard and the terminal |
| `src/marketpulse/dashboard/` | Pages, charts, style |
| `tests/` | Unit and interface tests, without network |

### Choices worth knowing

- **Same trading days for everyone.** A day is kept only if the three series have a price.
- **Price returns.** Dividends are left out on both sides, because the NASDAQ Composite and the
  CAC 40 do not include them either.
- **Sharpe ratio** uses 252 trading days and a 3% risk-free rate, set in `config.py`.
- **Bloomberg** was optional and is not connected. The Data page only lists the Bloomberg codes.

The interface was designed first in
[Figma](https://www.figma.com/design/xzcKvN1viCxBoYPAmSdkul).

## Quality and releases

```bash
make check    # Ruff, then pytest
```

Every pull request runs Ruff, pytest on Python 3.12 and 3.14, a full Linux installation, and the
package build. Pushing a tag such as `v2.0.0` publishes a GitHub release with the package.

To contribute: open an issue, create a branch (`feature/...`, `fix/...`, `docs/...`), open a pull
request that closes the issue, and merge once the checks are green.

## Credits

Prices come from Yahoo Finance through [yfinance](https://github.com/ranaroussi/yfinance), for
educational use. Font: IBM Plex Sans, under the SIL Open Font License. The labs that led to
this version are in the
[first team repository](https://github.com/Vinsmoke88/esilv-marketpulse-g06-t05).

This is a school project, not investment advice.
