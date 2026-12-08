"""Regular coupon-date pricing with nominal annual YTM compounded m times."""

from dataclasses import dataclass
from math import fsum, isclose, isfinite


def finite(value: float, name: str) -> None:
    """Reject booleans, non-numeric values, NaN, and infinity early."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{name} must be a finite number")


@dataclass(frozen=True)
class Bond:
    """One bond unit; face_value is dollars per unit, not portfolio notional.

    Settlement is immediately after a coupon, so accrued interest is zero.
    The next coupon is one complete period away. Zero coupons are supported.
    """

    face_value: float
    coupon_rate: float
    maturity_years: float
    frequency: int = 2

    def __post_init__(self) -> None:
        for name in ("face_value", "coupon_rate", "maturity_years"):
            finite(getattr(self, name), name)
        if self.face_value <= 0 or self.coupon_rate < 0 or self.maturity_years <= 0:
            raise ValueError("Require positive face/maturity and nonnegative coupon")
        if type(self.frequency) is not int or self.frequency not in (1, 2):
            raise ValueError("frequency must be integer 1 (annual) or 2 (semiannual)")
        periods = self.maturity_years * self.frequency
        if not isclose(periods, round(periods), abs_tol=1e-9, rel_tol=0):
            raise ValueError("maturity_years * frequency must be a whole number; no stub coupons")
        if round(periods) < 1:
            raise ValueError("At least one payment period is required")

    @property
    def periods(self) -> int:
        return round(self.maturity_years * self.frequency)

    def validate_yield(self, yield_rate: float) -> None:
        finite(yield_rate, "yield_rate")
        if 1 + yield_rate / self.frequency <= 0:
            raise ValueError("Yield requires 1 + yield_rate / frequency > 0")

    def cashflows(self) -> tuple[tuple[float, float], ...]:
        """Return (time in years, dollars), principal included only at maturity."""
        coupon = self.face_value * self.coupon_rate / self.frequency
        return tuple((k / self.frequency, coupon + (self.face_value if k == self.periods else 0))
                     for k in range(1, self.periods + 1))

    def present_values(self, yield_rate: float) -> tuple[tuple[float, float], ...]:
        self.validate_yield(yield_rate)
        base = 1 + yield_rate / self.frequency
        try:
            values = tuple((t, cf / base ** k)
                           for k, (t, cf) in enumerate(self.cashflows(), start=1))
        except (OverflowError, ZeroDivisionError) as exc:
            raise ValueError("Yield/maturity exceeds floating-point pricing range") from exc
        if any(not isfinite(pv) for _, pv in values):
            raise ValueError("Nonfinite present value")
        return values

    def price(self, yield_rate: float) -> float:
        """Full dollar price of one unit at a nominal annual yield."""
        price = fsum(pv for _, pv in self.present_values(yield_rate))
        if not isfinite(price) or price <= 0:
            raise ValueError("Price must be finite and positive")
        return price
