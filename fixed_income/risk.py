"""Analytical yield derivatives and independent bump-and-reprice estimates."""

from dataclasses import dataclass
from math import fsum
from .bond import Bond, finite

BP = 0.0001


@dataclass(frozen=True)
class BondRisk:
    price: float
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01_analytical: float
    dv01_central: float
    dv01_up: float
    dollar_convexity: float


def bond_risk(bond: Bond, yield_rate: float, bump_bps: float = 1.0) -> BondRisk:
    """Durations in years, convexity in years squared, DV01 in dollars/bp.

    Central DV01 = [P(y-h) - P(y+h)] / (2 * bump_bps), h=bump_bps/10000.
    Up DV01 = [P(y) - P(y+h)] / bump_bps (one-sided, finite change).
    All risk numbers describe one long bond unit. Position sign is applied later.
    """
    finite(bump_bps, "bump_bps")
    if bump_bps <= 0:
        raise ValueError("bump_bps must be positive")
    p = bond.price(yield_rate)
    pvs = bond.present_values(yield_rate)
    m = bond.frequency
    base = 1 + yield_rate / m
    mac = fsum(t * pv for t, pv in pvs) / p
    mod = mac / base
    # Differentiating (1+y/m)^(-k) twice gives k(k+1)/m^2.
    dollar_conv = fsum(k * (k + 1) * pv / (m * m * base * base)
                      for k, (_, pv) in enumerate(pvs, start=1))
    h = bump_bps * BP
    down, up = bond.price(yield_rate - h), bond.price(yield_rate + h)
    return BondRisk(p, mac, mod, dollar_conv / p, p * mod * BP,
                    (down - up) / (2 * bump_bps), (p - up) / bump_bps, dollar_conv)


def approximate_pnl(risk: BondRisk, shock_bps: float, quadratic: bool = False) -> float:
    finite(shock_bps, "shock_bps")
    dy = shock_bps * BP
    linear = -risk.dv01_analytical * shock_bps
    return linear + (0.5 * risk.dollar_convexity * dy * dy if quadratic else 0)
