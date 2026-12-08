"""Optional static research charts. Matplotlib is imported only when requested."""

from pathlib import Path
from .portfolio import Portfolio
from .scenarios import YieldShock, analyze_scenario


def create_charts(portfolio: Portfolio, hedged: Portfolio, scenarios: tuple[YieldShock, ...],
                  output_dir: Path) -> list[Path]:
    # Use the object-oriented renderer: no GUI/backend or IPython integration.
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    colors = ["#1565a8", "#d97822", "#29916c"]
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    def figure(figsize, nrows=1, sharex=False):
        fig = Figure(figsize=figsize, dpi=130)
        FigureCanvasAgg(fig)
        return fig, fig.subplots(nrows=nrows, sharex=sharex)

    def save(fig, name):
        for ax in fig.axes:
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
        fig.text(0.01, 0.01, "Hypothetical data | Coupon-date YTM model | USD", fontsize=8, color="#555555")
        fig.tight_layout(rect=(0, .04, 1, 1))
        path = output_dir / name
        fig.savefig(path)
        paths.append(path)

    shocks = list(range(-200, 201, 10))
    results = [analyze_scenario(portfolio, YieldShock.parallel("sweep", b))["totals"] for b in shocks]
    fig, axes = figure((9, 7), nrows=2, sharex=True)
    for key, label, color in zip(["full_repricing_pnl", "linear_pnl", "duration_convexity_pnl"],
                                 ["Full model repricing", "Duration only", "Duration + convexity"], colors):
        axes[0].plot(shocks, [r[key] / 1e6 for r in results], label=label, color=color)
    for key, label, color in [("linear_error", "Duration error", colors[1]),
                               ("duration_convexity_error", "Duration + convexity error", colors[2])]:
        axes[1].plot(shocks, [r[key] / 1000 for r in results], label=label, color=color)
    axes[0].set(title="Parallel yield shocks: repricing versus approximations", ylabel="P&L (USD millions)")
    axes[1].set(xlabel="Yield shock (basis points)", ylabel="Estimate - repricing (USD thousands)")
    for ax in axes:
        ax.axhline(0, color="#888888", lw=.7)
        ax.grid(alpha=.15)
        ax.legend()
    save(fig, "repricing_vs_approximations.png")

    rows = portfolio.position_risks()
    fig, ax = figure((9, 4.5))
    ax.bar([r["name"] for r in rows], [r["dv01_analytical"] for r in rows], color=colors[0])
    ax.set(title="Which position contributes the most parallel DV01?", ylabel="Signed DV01 (USD / bp)")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    ax.axhline(0, color="#888888", lw=.7)
    save(fig, "position_dv01.png")

    before, after = portfolio.maturity_dv01(), hedged.maturity_dv01()
    labels = sorted(before.keys() | after.keys(), key=lambda s: float(s[:-1]))
    x = list(range(len(labels)))
    fig, ax = figure((9, 4.5))
    ax.bar([i - .2 for i in x], [before.get(k, 0) for k in labels], width=.4, color=colors[0], label="Before hedge")
    ax.bar([i + .2 for i in x], [after.get(k, 0) for k in labels], width=.4, color=colors[1], label="After hedge")
    ax.set_xticks(x, labels)
    ax.axhline(0, color="#888888", lw=.7)
    ax.set(title="Parallel neutrality leaves maturity exposure", ylabel="Signed DV01 (USD / bp)",
           xlabel="Whole-bond maturity groups (not key-rate DV01)")
    ax.legend()
    save(fig, "hedge_maturity_exposure.png")

    selected = [s for s in scenarios if s.name != "No change"]
    fig, ax = figure((11, 6))
    y = list(range(len(selected)))
    for offset, book, label, color in [(-.2, portfolio, "Before hedge", colors[0]),
                                       (.2, hedged, "After hedge", colors[1])]:
        values = [analyze_scenario(book, s)["totals"]["full_repricing_pnl"] / 1000 for s in selected]
        ax.barh([i + offset for i in y], values, height=.4, label=label, color=color)
    ax.set_yticks(y, [s.name.replace("Hypothetical ", "") for s in selected])
    ax.axvline(0, color="#888888", lw=.7)
    ax.set(title="Cash-bond DV01 hedge: residual scenario P&L", xlabel="Full model repricing P&L (USD thousands)")
    ax.legend()
    save(fig, "scenario_pnl_before_after.png")
    return paths
