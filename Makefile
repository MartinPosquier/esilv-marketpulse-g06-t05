.PHONY: setup run report lint format test check build clean

VENV ?= .venv
PY := $(VENV)/bin/python

setup:            ## Create the virtual environment and install everything
	bash scripts/setup.sh

run:              ## Start the dashboard on http://127.0.0.1:8050
	$(PY) -m marketpulse serve

report:           ## Print the comparison in the terminal
	$(PY) -m marketpulse report

lint:             ## Check code quality
	$(PY) -m ruff check . && $(PY) -m ruff format --check .

format:           ## Fix style automatically
	$(PY) -m ruff check --fix . && $(PY) -m ruff format .

test:             ## Run the unit tests
	$(PY) -m pytest -m "not network"

check: lint test  ## What the CI runs on every pull request

build:            ## Build the installable package in dist/
	$(PY) -m build

clean:
	rm -rf build dist .pytest_cache .ruff_cache .cache src/*.egg-info
