# Local validation results

Validated on **December 8, 2026**, using Windows and CPython **3.12.10**.
This is a record of executed local checks, not a claim of live-market validation
or remotely executed GitHub CI.

| Check | Result |
|---|---|
| Standard-library test suite | **55 tests passed**, including parameterized subcases |
| Clean virtual environment without Matplotlib | All 55 tests passed |
| `python main.py` and `python -m fixed_income` | Both ran successfully |
| Built wheel installed into a clean environment | Successful; no runtime dependencies required |
| Installed module and `fi-risk` command outside source tree | Successful; bundled CSV/JSON data found |
| Default scenario report | 8 scenarios, before and after hedge |
| Export reconciliation | 16 total rows, 72 position/scenario rows, 41 parallel-sweep rows |
| Optional chart workflow | Four PNGs generated and visually inspected |
| Notebook schema | Valid nbformat 4.5 notebook |
| Notebook execution | All 8 code cells executed through a Jupyter kernel, with no cell errors |

The full unit-test log is in `example_output/test_results.txt`. The archive
packaging check also extracts the ZIP to a fresh directory, reruns the tests,
and executes the CLI there before the ZIP is delivered.

## What the tests establish

- Annual price agrees with a fixed numerical benchmark; semiannual price agrees
  with an independent annuity formula.
- Coupon equals yield gives par; zero yield gives undiscounted cash flows.
- Zero-coupon duration and convexity agree with closed forms for both frequencies.
- Analytical DV01 agrees with independent small central differences across
  maturities, frequencies, zero yields, and negative yields.
- Analytical convexity agrees with numerical second derivatives.
- Numerical DV01 correctly normalizes custom bump sizes; central differences
  are closer to the derivative than a one-sided bump in the tested examples.
- Price decreases with yield and is convex for the tested plain bonds.
- Dollar risk scales with quantity and signed long/short aggregation reconciles.
- Zero/near-zero net market value returns undefined normalized ratios safely.
- Parallel, nonparallel, endpoint, interpolation, and no-change scenarios behave
  as specified; full scenario P&L reconciles to the change in market value.
- Fractional hedge sizing reaches target analytical DV01; lot rounding respects
  its bound and half-lot convention; neutral books retain twist/convexity risk.
- Invalid numerical inputs, yield domains, duplicate names, malformed node
  structures, input headers, and missing files are handled in the tested cases.
- Exported JSON and CSVs reconcile with API results; CLI error messages and
  whole-unit hedge rounding behave as documented.

## Numerical example independently inspectable in the exports

| Metric | Computed result |
|---|---:|
| Starting face notional | $50,000,000.00 |
| Starting market value | $49,908,346.87 |
| Modified duration | 6.54997638 |
| Analytical DV01 | $32,689.84929876/bp |
| Central 1 bp DV01 | $32,689.86074994/bp |
| Upward 1 bp finite-change DV01 | $32,670.64631657/bp |
| Hedge quantity, $1,000 face per unit | -40,955.197063 units |
| Post-hedge analytical DV01 | Approximately $0/bp (floating-point tolerance) |
| Post-hedge central 1 bp DV01 | Approximately $0.006058/bp |
| Post-hedge +100 bp full model P&L | +$30,522.88 |
| Post-hedge opposing-end twist full model P&L | -$241,053.32 |

The central measure's small residual is expected: the hedge targets the
analytical derivative, and a finite central bump includes higher-order terms.

For the unhedged +100 bp case, duration-only error is approximately
-$181,332.25 and duration-plus-convexity error is +$10,812.02. That is about a
94% reduction in absolute approximation error **in this example**, not a general
performance guarantee. Under the larger +250 bp stress, higher-order errors grow.

## Plotting and notebook environment

The four supplied PNGs were rendered with Matplotlib **3.8.4**. The notebook was
validated/executed with nbformat **5.11.1**, nbclient **0.11.0**, and ipykernel
**7.4.0**. Chart rendering uses Matplotlib's direct Agg canvas and does not depend
on GUI or IPython plotting integration.

## Limits of these checks

No production pricing vendor, actual Treasury settlement schedule, live market
quotes, historical returns, or Fed transmission model was used. Test success
means mathematical and workflow consistency for the stated coupon-date YTM
model. Python 3.10/3.13 and Linux are included in the provided CI configuration
but have not been executed here. Optional dependency versions beyond the
environment listed above have not been exhaustively tested.
