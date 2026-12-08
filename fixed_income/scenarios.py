"""Hypothetical shocks to bond YTMs, interpolated by remaining maturity."""

from dataclasses import dataclass
from math import fsum
from .bond import finite
from .portfolio import Portfolio
from .risk import BP, approximate_pnl, bond_risk


@dataclass(frozen=True)
class YieldShock:
    name: str
    nodes: tuple[tuple[float, float], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Scenario requires a name")
        if not isinstance(self.nodes, (list, tuple)) or not self.nodes:
            raise ValueError("Scenario needs at least one (maturity, shock_bps) node")
        for node in self.nodes:
            if not isinstance(node, (list, tuple)) or len(node) != 2:
                raise ValueError("Each node must contain maturity and shock_bps")
            t, bps = node
            finite(t, "node maturity")
            finite(bps, "node shock_bps")
            if t <= 0:
                raise ValueError("Node maturities must be positive")
        object.__setattr__(self, "nodes", tuple(tuple(node) for node in self.nodes))
        if any(a[0] >= b[0] for a, b in zip(self.nodes, self.nodes[1:])):
            raise ValueError("Node maturities must be strictly increasing")

    @classmethod
    def parallel(cls, name: str, shock_bps: float) -> "YieldShock":
        return cls(name, ((1.0, shock_bps),))

    def at(self, maturity_years: float) -> float:
        """Linear interpolation; flat shock extrapolation outside end nodes."""
        finite(maturity_years, "maturity_years")
        if maturity_years <= 0:
            raise ValueError("maturity_years must be positive")
        if maturity_years <= self.nodes[0][0]:
            return self.nodes[0][1]
        for (t0, s0), (t1, s1) in zip(self.nodes, self.nodes[1:]):
            if maturity_years <= t1:
                return s0 + (s1 - s0) * (maturity_years - t0) / (t1 - t0)
        return self.nodes[-1][1]


def analyze_scenario(portfolio: Portfolio, shock: YieldShock) -> dict:
    rows = []
    for pos in portfolio.positions:
        bps = shock.at(pos.bond.maturity_years)
        r = bond_risk(pos.bond, pos.yield_rate)
        new_yield = pos.yield_rate + bps * BP
        try:
            new_price = pos.bond.price(new_yield)
        except ValueError as exc:
            raise ValueError(f"Scenario {shock.name!r}, position {pos.name!r}: {exc}") from exc
        exact = pos.quantity * (new_price - r.price)
        linear = pos.quantity * approximate_pnl(r, bps)
        quadratic = pos.quantity * approximate_pnl(r, bps, quadratic=True)
        rows.append({"name": pos.name, "shock_bps": bps, "new_yield": new_yield,
                     "base_market_value": pos.quantity * r.price,
                     "shocked_market_value": pos.quantity * new_price,
                     "full_repricing_pnl": exact, "linear_pnl": linear,
                     "duration_convexity_pnl": quadratic,
                     "linear_error": linear - exact, "duration_convexity_error": quadratic - exact})
    keys = ("base_market_value", "shocked_market_value", "full_repricing_pnl", "linear_pnl",
            "duration_convexity_pnl", "linear_error", "duration_convexity_error")
    return {"scenario": shock.name, "positions": rows,
            "totals": {key: fsum(row[key] for row in rows) for key in keys}}
