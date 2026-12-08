"""Run the complete reproducible example: python -m fixed_income."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from .bond import Bond
from .hedging import size_dv01_hedge
from .io import DATA_DIR, load_portfolio, load_scenarios, write_csv
from .portfolio import Portfolio
from .scenarios import YieldShock, analyze_scenario


def run_analysis(portfolio: Portfolio, scenarios: tuple[YieldShock, ...],
                 output_dir: Path, charts: bool = False, lot_size: float | None = None) -> dict:
    # A deliberately invented par 10Y cash bond, $1,000 face per unit.
    hedge = size_dv01_hedge(portfolio, Bond(1000, .045, 10, 2), .045, lot_size=lot_size)
    hedged = Portfolio(portfolio.positions + (hedge.position,))
    before = [analyze_scenario(portfolio, s) for s in scenarios]
    after = [analyze_scenario(hedged, s) for s in scenarios]
    report = {
        "metadata": {"data_type": "hypothetical", "currency": "USD", "rates": "decimal nominal annual YTM",
                     "dv01_units": "USD per basis point; signed by position",
                     "valuation": "immediately after coupon, zero accrued interest",
                     "scenario_error": "approximation minus full model repricing",
                     "hedge": "hypothetical 10Y 4.5% semiannual cash bond at 4.5% YTM; no funding leg",
                     "scenario_mapping": "linear interpolation of YTM shock by bond maturity; flat endpoints"},
        "input_positions": [asdict(p) for p in portfolio.positions],
        "input_scenarios": [asdict(s) for s in scenarios],
        "portfolio_before": portfolio.summary(), "portfolio_after": hedged.summary(),
        "position_risks_before": portfolio.position_risks(),
        "position_risks_after": hedged.position_risks(),
        "maturity_dv01_before": portfolio.maturity_dv01(),
        "maturity_dv01_after": hedged.maturity_dv01(),
        "hedge": asdict(hedge), "scenarios_before": before, "scenarios_after": after,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_csv(output_dir / "position_risks_before.csv", report["position_risks_before"])
    write_csv(output_dir / "position_risks_after.csv", report["position_risks_after"])
    totals = []
    details = []
    for label, results in [("before", before), ("after", after)]:
        for result in results:
            totals.append({"book": label, "scenario": result["scenario"], **result["totals"]})
            details.extend({"book": label, "scenario": result["scenario"], **r} for r in result["positions"])
    write_csv(output_dir / "scenario_totals.csv", totals)
    write_csv(output_dir / "scenario_positions.csv", details)
    sweep = []
    for bps in range(-200, 201, 10):
        result = analyze_scenario(portfolio, YieldShock.parallel("parallel sweep", bps))
        sweep.append({"shock_bps": bps, **result["totals"]})
    write_csv(output_dir / "parallel_sweep.csv", sweep)
    if charts:
        from .plotting import create_charts
        create_charts(portfolio, hedged, scenarios, output_dir / "charts")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hypothetical fixed-income portfolio risk and Fed scenario analyzer")
    parser.add_argument("--portfolio", type=Path, default=DATA_DIR / "portfolio.csv", help="Input CSV; notional is signed USD face")
    parser.add_argument("--scenarios", type=Path, default=DATA_DIR / "scenarios.json", help="Hypothetical YTM scenario JSON")
    parser.add_argument("--output", type=Path, default=Path("analysis_output"))
    parser.add_argument("--charts", action="store_true", help="Generate PNGs (requires matplotlib)")
    parser.add_argument("--lot-size", type=float, default=None, help="Optional hedge lot in units; 1 unit = $1,000 face")
    args = parser.parse_args(argv)
    try:
        if args.charts:
            try:
                import matplotlib  # noqa: F401
            except ImportError as exc:
                raise ValueError('Charts require: python -m pip install ".[charts]"') from exc
        report = run_analysis(load_portfolio(args.portfolio), load_scenarios(args.scenarios),
                              args.output, args.charts, args.lot_size)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    summary, hedge = report["portfolio_before"], report["hedge"]
    print("HYPOTHETICAL DATA | USD | coupon-date, nominal YTM model")
    print(f"Portfolio market value: ${summary['net_market_value']:,.2f}")
    print(f"Modified duration: {summary['modified_duration'] if summary['modified_duration'] is not None else 'undefined'}")
    print(f"Analytical DV01: ${summary['dv01_analytical']:,.2f}/bp")
    print(f"Central-bump DV01: ${summary['dv01_central']:,.2f}/bp")
    print(f"Hedge quantity: {hedge['executed_quantity']:,.6f} units (negative = short)")
    print(f"Residual analytical DV01: ${hedge['residual_dv01']:,.8f}/bp")
    print("\nScenario | Full repricing | Duration only | Duration + convexity | Hedged repricing")
    for b, a in zip(report["scenarios_before"], report["scenarios_after"]):
        t = b["totals"]
        print(f"{b['scenario']} | {t['full_repricing_pnl']:,.2f} | {t['linear_pnl']:,.2f} | "
              f"{t['duration_convexity_pnl']:,.2f} | {a['totals']['full_repricing_pnl']:,.2f}")
    print(f"\nReports written to {args.output.resolve()}")
    return 0
