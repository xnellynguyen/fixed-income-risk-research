"""Independent numerical and closed-form checks, not just implementation mirrors."""

import math
import unittest
from fixed_income import Bond, bond_risk
from fixed_income.risk import approximate_pnl


class BondPricingTests(unittest.TestCase):
    def test_annual_textbook_price(self):
        self.assertAlmostEqual(Bond(1000, .04, 5, 1).price(.05), 956.7052332936918, places=9)

    def test_semiannual_annuity_closed_form(self):
        # Independent annuity formula rather than summing the implementation's cashflows.
        expected = 20 * (1 - 1.025 ** -10) / .025 + 1000 * 1.025 ** -10
        self.assertAlmostEqual(Bond(1000, .04, 5, 2).price(.05), expected, places=9)

    def test_par_annual_and_semiannual(self):
        for m in (1, 2):
            for t in (1, 5, 30):
                with self.subTest(m=m, t=t):
                    self.assertAlmostEqual(Bond(1000, .045, t, m).price(.045), 1000, places=9)

    def test_zero_coupon_price(self):
        self.assertAlmostEqual(Bond(1000, 0, 5, 2).price(.04), 1000 / 1.02 ** 10)

    def test_zero_yield_undiscounted_cashflows(self):
        self.assertEqual(Bond(1000, .04, 5, 2).price(0), 1200)

    def test_negative_yield_in_valid_domain(self):
        self.assertGreater(Bond(1000, 0, 5, 2).price(-.01), 1000)

    def test_half_year_maturity(self):
        self.assertAlmostEqual(Bond(1000, .04, .5, 2).price(.05), 1020 / 1.025)

    def test_principal_paid_once(self):
        flows = Bond(1000, .04, 2, 2).cashflows()
        self.assertEqual(flows, ((.5, 20), (1, 20), (1.5, 20), (2, 1020)))

    def test_price_monotonicity_and_convexity(self):
        bond = Bond(1000, .04, 10, 2)
        low, mid, high = [bond.price(y) for y in (.03, .04, .05)]
        self.assertGreater(low, mid)
        self.assertGreater(mid, high)
        self.assertGreater(low + high, 2 * mid)

    def test_notional_scaling(self):
        self.assertAlmostEqual(Bond(2000, .04, 5).price(.05), 2 * Bond(1000, .04, 5).price(.05))

    def test_invalid_terms(self):
        cases = [(0, .04, 5, 2), (-100, .04, 5, 2), (1000, -.04, 5, 2),
                 (1000, .04, 0, 2), (1000, .04, -1, 2), (1000, .04, 1.25, 2),
                 (1000, .04, 1.5, 1), (1000, .04, 5, 4), (1000, .04, 5, True),
                 (1000, .04, 5, 2.0), (math.inf, .04, 5, 2), (1000, math.nan, 5, 2),
                 (1000, .04, math.inf, 2), (True, .04, 5, 2), (1000, .04, 1e-12, 2)]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                Bond(*args)

    def test_invalid_yields(self):
        for m in (1, 2):
            for y in (-m, -m - .1, math.nan, math.inf, True):
                with self.subTest(m=m, y=y), self.assertRaises(ValueError):
                    Bond(1000, .04, 5, m).price(y)


class RiskTests(unittest.TestCase):
    def test_zero_coupon_closed_form_durations(self):
        for m in (1, 2):
            r = bond_risk(Bond(1000, 0, 5, m), .05)
            self.assertAlmostEqual(r.macaulay_duration, 5)
            self.assertAlmostEqual(r.modified_duration, 5 / (1 + .05 / m))
            self.assertAlmostEqual(r.convexity, 5 * (5 + 1 / m) / (1 + .05 / m) ** 2)

    def test_coupon_macaulay_less_than_maturity(self):
        for m in (1, 2):
            r = bond_risk(Bond(1000, .04, 10, m), .05)
            self.assertLess(r.macaulay_duration, 10)
            self.assertGreater(r.macaulay_duration, 0)
            self.assertAlmostEqual(r.modified_duration, r.macaulay_duration / (1 + .05 / m))

    def test_dv01_matches_independent_small_finite_difference(self):
        for m in (1, 2):
            for y in (-.01, 0, .05):
                for maturity in (1, 5, 30):
                    with self.subTest(m=m, y=y, maturity=maturity):
                        bond = Bond(1000, .04, maturity, m)
                        h = 1e-6
                        numerical = (bond.price(y - h) - bond.price(y + h)) / (2 * h) * .0001
                        self.assertAlmostEqual(bond_risk(bond, y).dv01_analytical, numerical, delta=abs(numerical) * 1e-7)

    def test_convexity_matches_second_difference(self):
        for m in (1, 2):
            bond = Bond(1000, .04, 5, m)
            y, h = .05, 1e-4
            r = bond_risk(bond, y)
            numerical = (bond.price(y + h) - 2 * bond.price(y) + bond.price(y - h)) / (h * h)
            self.assertAlmostEqual(r.dollar_convexity, numerical, delta=r.dollar_convexity * 1e-6)

    def test_central_bump_normalization(self):
        bond = Bond(1000, .04, 5, 2)
        r = bond_risk(bond, .05, bump_bps=2)
        self.assertAlmostEqual(r.dv01_central, (bond.price(.0498) - bond.price(.0502)) / 4)
        self.assertAlmostEqual(r.dv01_up, (bond.price(.05) - bond.price(.0502)) / 2)

    def test_central_more_accurate_than_one_sided(self):
        r = bond_risk(Bond(1000, .04, 10, 2), .05)
        self.assertLess(abs(r.dv01_central - r.dv01_analytical), abs(r.dv01_up - r.dv01_analytical))
        self.assertLess(r.dv01_up, r.dv01_analytical)

    def test_dv01_bumps_reject_invalid_domain(self):
        with self.assertRaises(ValueError):
            bond_risk(Bond(1000, .04, 1, 1), -.99995)

    def test_invalid_bumps_and_shocks(self):
        bond = Bond(1000, .04, 5)
        for bump in (0, -1, math.inf, math.nan, True):
            with self.subTest(bump=bump), self.assertRaises(ValueError):
                bond_risk(bond, .05, bump)
        with self.assertRaises(ValueError):
            approximate_pnl(bond_risk(bond, .05), math.nan)

    def test_convexity_improves_moderate_shocks(self):
        bond = Bond(1000, .04, 10, 2)
        r = bond_risk(bond, .05)
        for shock in (-100, -25, 25, 100):
            exact = bond.price(.05 + shock / 10000) - r.price
            self.assertLess(abs(approximate_pnl(r, shock, True) - exact), abs(approximate_pnl(r, shock) - exact))

    def test_linear_approximation_error_scales_quadratically(self):
        bond = Bond(1000, .04, 5, 2)
        r = bond_risk(bond, .05)
        errors = [abs(approximate_pnl(r, b) - (bond.price(.05 + b / 10000) - r.price)) for b in (1, 2)]
        self.assertAlmostEqual(errors[1] / errors[0], 4, delta=.01)


if __name__ == "__main__":
    unittest.main()
