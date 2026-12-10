# Fixed-Income Portfolio Risk & Fed Scenario Analyzer

A runnable Python research project for learning bond mathematics and explaining
portfolio risk in a finance interview, including a Schonfeld application.
The code favors explicit cash flows and readable formulas. It is an educational
work sample, with no affiliation with Schonfeld and no claim about its internal systems.

**Every bond, yield, and scenario supplied here is invented.** No live market
data, Fed forecast, realized trading P&L, or backtest is presented. This project
includes local validation results and a GitHub Actions test workflow.

## Start here

Requires Python 3.10 or newer. Unzip the repository and open a terminal in this
directory, beside `main.py`. The core and test suite need no third-party packages.

```bash
python main.py
python -m unittest discover -s tests -v
```

The first command prints risk and scenario results and creates `analysis_output/`
with JSON and CSV reports. `python -m fixed_income` does the same thing.

For charts, install the optional plotting dependency in a virtual environment.
On Windows PowerShell (activation is not required):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[charts]"
.\.venv\Scripts\python.exe main.py --charts
```

On macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install ".[charts]"
.venv/bin/python main.py --charts
```

Installation also exposes the `fi-risk` command inside that environment.
An internet connection is needed only to obtain optional dependencies or build
tools during installation; the analysis itself runs offline.

## What is included

| File | Purpose |
|---|---|
| `fixed_income/bond.py` | Regular annual/semiannual cash flows and dollar pricing |
| `fixed_income/risk.py` | Macaulay/modified duration, convexity, analytical and numerical DV01 |
| `fixed_income/portfolio.py` | Long/short positions, signed aggregation and maturity groups |
| `fixed_income/scenarios.py` | Parallel and interpolated nonparallel YTM shocks; three P&L methods |
| `fixed_income/hedging.py` | Cash-bond DV01 hedge sizing and optional lot rounding |
| `fixed_income/io.py` | CSV/JSON inputs and exports |
| `fixed_income/main.py` | Complete command-line workflow |
| `fixed_income/plotting.py` | Four optional PNG charts |
| `fixed_income/data/` | Bundled hypothetical portfolio and scenarios |
| `notebooks/walkthrough.ipynb` | Guided calculations and experiments |
| `docs/methodology.md` | Formulas, conventions, signs, and limitations |
| `tests/` | Closed-form, derivative, portfolio, scenario, hedge, input and CLI checks |
| `example_output/` | Reports and charts generated from the supplied data |
| `VALIDATION.md` | Actual local validation results and scope |
| `.github/workflows/tests.yml` | GitHub Actions tests on Python 3.10, 3.12, and 3.13 |

## Example portfolio and results

The example starts with $50 million of face value. Prices and yields use the same
nominal annual compounding frequency within each bond. Dollar prices are per
$1,000 face; quantity is signed face notional divided by $1,000.

| Bond | Face notional | Coupon | Maturity | Payments/year | Hypothetical YTM |
|---|---:|---:|---:|---:|---:|
| A | $10m | 3.5% | 2 years | 2 | 4.2% |
| B | $15m | 4.0% | 5 years | 1 | 4.3% |
| C | $20m | 4.5% | 10 years | 2 | 4.5% |
| D | $5m | 5.0% | 30 years | 2 | 4.7% |

Values computed by this repository:

- Market value: **$49,908,346.87**.
- Modified duration: **6.54998 years**.
- Analytical parallel DV01: **$32,689.85/bp**.
- Central 1 bp bump DV01: **$32,689.86/bp**.
- Fractional cash-bond hedge: short **40,955.197063 units**, about $40.955m
  face of the hypothetical 10Y 4.5% semiannual bond at a 4.5% YTM.

| Hypothetical shock | Full model P&L | Duration only | Duration + convexity | Hedged full model P&L |
|---|---:|---:|---:|---:|
| Parallel +25 bp | -$805,413.54 | -$817,246.23 | -$805,237.22 | +$2,162.78 |
| Parallel +100 bp | -$3,087,652.68 | -$3,268,984.93 | -$3,076,840.66 | +$30,522.88 |
| Fed easing / steepening | +$526,854.77 | +$522,049.62 | +$526,826.57 | +$32,977.45 |
| Opposing-end twist | +$586,031.37 | +$554,613.33 | +$584,912.12 | -$241,053.32 |

The hedge sets **analytical parallel DV01** to zero up to floating-point error.
It leaves convexity and nonparallel exposure. Notice how the twist produces a
loss after hedging even though parallel first-order exposure is neutral.
The hedge has no funding/cash leg, so before/after market values are different.

![Repricing and approximation errors](example_output/charts/repricing_vs_approximations.png)

![Maturity exposure before and after hedging](example_output/charts/hedge_maturity_exposure.png)

## Change the inputs

```bash
python main.py --portfolio my_portfolio.csv --scenarios my_scenarios.json --output my_results --charts
python main.py --lot-size 1 --output rounded_hedge_results
```

The latter rounds the hedge to whole bond units ($1,000 face per hedge unit),
then recomputes residual DV01 and scenario P&L. Without this option the hedge
uses fractional units for an exact first-order teaching example.

Copy the supplied data files as templates. CSV columns must be:

```text
name,face_value,coupon_rate,maturity_years,frequency,yield_rate,notional
```

- Rates are **decimals**: `0.05` is 5%; `0.0001` is 1 bp.
- `notional` is signed **face value in USD**, not market value. Negative is short.
- `frequency` is integer `1` or `2`; `maturity_years * frequency` must be a
  positive whole number. Semiannual 2.5-year bonds are valid; stub coupons are not.
- Yields may be negative when `1 + yield_rate / frequency > 0`. Numerical DV01
  also needs both bumped yields to satisfy that condition.
- Names must be unique. The CLI reserves `DV01 hedge` for its appended hedge.

Scenario JSON uses explicit basis-point shocks, not yield levels:

```json
{
  "data_type": "hypothetical",
  "scenarios": [
    {"name": "Parallel +25", "nodes": [[2, 25]]},
    {"name": "Twist", "nodes": [[2, -50], [10, 25], [30, 50]]}
  ]
}
```

Node maturities must be positive and strictly increasing. Shocks are linearly
interpolated at each **bond's maturity** and held flat beyond endpoint nodes.
A single node gives a parallel shock. The maturity labels do not denote Fed
policy rates or a bootstrapped zero curve.

## Use the Python API

```python
from fixed_income import Bond, Portfolio, Position, YieldShock, bond_risk, analyze_scenario, size_dv01_hedge

bond = Bond(face_value=1000, coupon_rate=0.04, maturity_years=5, frequency=2)
risk = bond_risk(bond, yield_rate=0.05)
book = Portfolio((Position("5Y long", bond, yield_rate=0.05, quantity=100),))
result = analyze_scenario(book, YieldShock.parallel("+100 bp", 100))
hedge = size_dv01_hedge(book, Bond(1000, 0.045, 10, 2), hedge_yield=0.045)

print(risk)
print(result["totals"])
print(hedge.executed_quantity, hedge.residual_dv01)
```

Use `book.position_risks()` for contributions and `book.summary()` for totals.
Custom hedge instruments and nonzero target DV01 are available through the API.
The CLI deliberately uses one fixed, clearly labeled example hedge.

## Read the exported results

- `report.json`: input snapshot, assumptions, signed risk, hedge sizing, and all
  scenario details before and after hedging. Undefined normalized ratios are `null`.
- `position_risks_before.csv`, `position_risks_after.csv`: per-position risk.
- `scenario_totals.csv`: two rows per scenario, one per book.
- `scenario_positions.csv`: each position's mapped shock, value, P&L, and errors.
- `parallel_sweep.csv`: -200 to +200 bp, stepping by 10 bp, before hedging.
- `charts/`: approximation comparison, DV01 contributions, maturity exposure,
  and before/after scenario P&L when `--charts` is set.

Errors mean **approximation minus full repricing** in dollars. Full repricing is
exact under this simplified model; it is not realized P&L. Portfolio duration
and convexity use signed net market value as the denominator. For a nearly
zero-net-value portfolio, these ratios are undefined (`None`/`null`), while
dollar exposures remain meaningful. Mixed-frequency portfolio Macaulay duration
is a weighted descriptive measure; no single compounding conversion maps it to
the portfolio modified duration.

## Notebook and learning path

Install `".[notebook]"` in your virtual environment and launch JupyterLab:

```bash
python -m pip install ".[notebook]"
python -m jupyterlab
```

Select the kernel for the environment where you installed the project, then open
`notebooks/walkthrough.ipynb` and run all cells. Read `bond.py`, `risk.py`,
`scenarios.py`, then `hedging.py` alongside the notebook. Its exercises cover
identical DV01, hedge residuals, and potential model extensions.

## Assumptions to explain in an interview

This is a deterministic, instantaneous YTM sensitivity model for bullet,
fixed-rate, option-free bonds on coupon dates. It excludes accrued-interest and
day-count schedules, spot-curve bootstrapping, separate credit spread factors,
options/prepayments, carry/rolldown, default, liquidity, transaction costs, repo,
short borrow, cash collateral, and hedge funding. A cash-bond hedge is not a
Treasury futures hedge: futures require their own contract/CTD/conversion-factor
and basis treatment. Maturity-group DV01 is **not key-rate DV01**.

Fed-labeled shocks are hand-selected examples; a policy-rate change does not
mechanically equal every Treasury yield change. There is no probability model,
scenario calibration, return forecast, VaR, or trading recommendation.

See [methodology and reference links](docs/methodology.md) and
[actual local validation results](VALIDATION.md). GitHub Actions results are
reported separately in the repository's Actions tab.

## Documentation and private learning journal

The shared [documentation pipeline](https://github.com/xnellynguyen/docs-resources/blob/main/automation/README.md) maintains this README, configured technical documentation, and the [major-update log](CHANGELOG.md) once daily after source changes. It runs centrally at 00:15 America/New_York; there is no per-repository documentation scheduler.

Dated study guides and learning chapters, with contents pages and exact code provenance, are kept in the private [learning journal](https://github.com/xnellynguyen/docs-resources/tree/main/fixed-income-risk-research). Source validation results remain in [VALIDATION.md](VALIDATION.md); an automated documentation run does not certify new source test or deployment results.
