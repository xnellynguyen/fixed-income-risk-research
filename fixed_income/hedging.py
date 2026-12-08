"""Size a cash-bond hedge against parallel first-order YTM exposure."""

from dataclasses import dataclass
from math import copysign, floor
from .bond import Bond, finite
from .portfolio import Portfolio, Position
from .risk import bond_risk


@dataclass(frozen=True)
class HedgeResult:
    position: Position
    portfolio_dv01_before: float
    target_dv01: float
    hedge_unit_dv01: float
    exact_quantity: float
    executed_quantity: float
    residual_dv01: float
    lot_size: float | None


def size_dv01_hedge(portfolio: Portfolio, hedge_bond: Bond, hedge_yield: float,
                   target_dv01: float = 0.0, lot_size: float | None = None,
                   name: str = "DV01 hedge") -> HedgeResult:
    """q = (target - portfolio DV01) / hedge-unit DV01.

    A negative q means sell/short units. Optional rounding uses nearest lot,
    with exact half lots rounded away from zero. No cash/funding leg is modeled.
    """
    finite(target_dv01, "target_dv01")
    if name in {p.name for p in portfolio.positions}:
        raise ValueError("Hedge name already exists in portfolio")
    if lot_size is not None:
        finite(lot_size, "lot_size")
        if lot_size <= 0:
            raise ValueError("lot_size must be positive")
    before = portfolio.summary()["dv01_analytical"]
    unit = bond_risk(hedge_bond, hedge_yield).dv01_analytical
    if unit <= 1e-12:
        raise ValueError("Hedge bond DV01 is too small for stable sizing")
    exact = (target_dv01 - before) / unit
    quantity = exact if lot_size is None else copysign(floor(abs(exact) / lot_size + 0.5) * lot_size, exact)
    pos = Position(name, hedge_bond, hedge_yield, quantity)
    return HedgeResult(pos, before, target_dv01, unit, exact, quantity,
                       before + quantity * unit, lot_size)
