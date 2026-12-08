"""Signed positions: positive quantity is long, negative is short."""

from dataclasses import dataclass
from math import fsum
from .bond import Bond, finite
from .risk import bond_risk


@dataclass(frozen=True)
class Position:
    name: str
    bond: Bond
    yield_rate: float
    quantity: float

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Position requires a nonempty name")
        self.bond.validate_yield(self.yield_rate)
        finite(self.quantity, "quantity")

    @property
    def notional(self) -> float:
        return self.quantity * self.bond.face_value


@dataclass(frozen=True)
class Portfolio:
    positions: tuple[Position, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "positions", tuple(self.positions))
        names = [p.name for p in self.positions]
        if len(names) != len(set(names)):
            raise ValueError("Position names must be unique")

    def position_risks(self) -> list[dict]:
        rows = []
        for pos in self.positions:
            r = bond_risk(pos.bond, pos.yield_rate)
            rows.append({"name": pos.name, "maturity_years": pos.bond.maturity_years,
                         "frequency": pos.bond.frequency, "yield_rate": pos.yield_rate,
                         "quantity": pos.quantity, "notional": pos.notional,
                         "unit_price": r.price, "market_value": pos.quantity * r.price,
                         "macaulay_duration": r.macaulay_duration,
                         "modified_duration": r.modified_duration, "convexity": r.convexity,
                         "dv01_analytical": pos.quantity * r.dv01_analytical,
                         "dv01_central": pos.quantity * r.dv01_central,
                         "dv01_up": pos.quantity * r.dv01_up,
                         "dollar_duration": pos.quantity * r.price * r.modified_duration,
                         "dollar_convexity": pos.quantity * r.dollar_convexity})
        return rows

    def summary(self) -> dict:
        rows = self.position_risks()
        total = lambda key: fsum(r[key] for r in rows)
        net = total("market_value")
        gross = fsum(abs(r["market_value"]) for r in rows)
        # Normalized ratios are unstable for nearly offsetting long/short books.
        defined = gross > 0 and abs(net) > 1e-10 * gross
        return {"net_market_value": net, "gross_market_value": gross,
                "net_notional": total("notional"),
                "dv01_analytical": total("dv01_analytical"),
                "dv01_central": total("dv01_central"), "dv01_up": total("dv01_up"),
                "dollar_duration": total("dollar_duration"),
                "dollar_convexity": total("dollar_convexity"),
                "modified_duration": total("dollar_duration") / net if defined else None,
                "macaulay_duration": fsum(r["market_value"] * r["macaulay_duration"] for r in rows) / net if defined else None,
                "convexity": total("dollar_convexity") / net if defined else None}

    def maturity_dv01(self) -> dict[str, float]:
        """Group whole-bond YTM DV01 by maturity. This is NOT key-rate DV01."""
        buckets: dict[str, float] = {}
        for row in self.position_risks():
            label = f"{row['maturity_years']:g}Y"
            buckets[label] = buckets.get(label, 0.0) + row["dv01_analytical"]
        return buckets
