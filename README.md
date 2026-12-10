# Fixed-Income Portfolio Risk & Fed Scenario Analyzer

A Python research project for learning bond mathematics and explaining portfolio risk. The code implements explicit cash-flow pricing, duration/convexity, scenario analysis, and DV01 hedging. It is an educational work sample.

**Every bond, yield, and scenario supplied here is invented.** No live market data, Fed forecast, or realized trading P&L is presented.

## Purpose

To provide a transparent, dependency-free engine for:
- Pricing bonds using standard coupon-date conventions.
- Calculating analytical and numerical risk sensitivities (DV01, duration, convexity).
- Aggregating portfolio-level risk with signed long/short positions.
- Analyzing portfolio P&L under parallel and nonparallel yield shocks.
- Sizing cash-bond hedges to neutralize parallel DV01.

## Architecture

- `fixed_income/bond.py`: Core pricing model.
- `fixed_income/risk.py`: Analytical derivatives and numerical bump-and-reprice.
- `fixed_income/portfolio.py`: Signed position aggregation.
- `fixed_income/scenarios.py`: Interpolated maturity-dependent yield shocks.
- `fixed_income/hedging.py`: DV01-neutral hedge sizing.
- `fixed_income/io.py`: CSV/JSON data ingestion and report export.
- `fixed_income/main.py`: CLI workflow and report generation.

## Setup and Commands

Requires Python 3.10+. No third-party dependencies are required for core analysis.

```bash
# Run analysis and generate reports
python -m fixed_income --output analysis_output

# Run tests
python -m unittest discover -s tests -v

# Install optional plotting dependencies
python -m pip install ".[charts]"
python -m fixed_income --charts
```

## Configuration

- `--portfolio`: Path to input CSV (columns: `name`, `face_value`, `coupon_rate`, `maturity_years`, `frequency`, `yield_rate`, `notional`).
- `--scenarios`: Path to input JSON (structure: `data_type: "hypothetical"`, `scenarios: [{name, nodes: [[maturity, shock_bps]]}]`).
- `--lot-size`: Optional float to round hedge quantity to nearest lot.

## Limitations

- Deterministic, instantaneous YTM model for bullet, fixed-rate, option-free bonds.
- Excludes accrued interest, day-count schedules, spot-curve bootstrapping, credit spreads, and funding/repo legs.
- Maturity-group DV01 is not key-rate duration.

## Documentation

See [CHANGELOG.md](CHANGELOG.md) and [docs/methodology.md](docs/methodology.md) for detailed formulas and conventions.
