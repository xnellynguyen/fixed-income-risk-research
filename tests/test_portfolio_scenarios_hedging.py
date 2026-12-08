import math
import unittest
from fixed_income import Bond, Portfolio, Position, YieldShock, analyze_scenario, bond_risk, size_dv01_hedge


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.bond = Bond(1000, .04, 5, 2)
        self.long = Position("long", self.bond, .05, 10)
        self.short = Position("short", self.bond, .05, -3)

    def test_signed_aggregation(self):
        summary = Portfolio((self.long, self.short)).summary()
        r = bond_risk(self.bond, .05)
        self.assertAlmostEqual(summary["net_market_value"], 7 * r.price)
        self.assertAlmostEqual(summary["gross_market_value"], 13 * r.price)
        self.assertAlmostEqual(summary["dv01_analytical"], 7 * r.dv01_analytical)
        self.assertAlmostEqual(summary["modified_duration"], r.modified_duration)
        self.assertAlmostEqual(summary["dollar_convexity"], 7 * r.dollar_convexity)
        self.assertEqual(summary["net_notional"], 7000)

    def test_market_value_weighted_metrics(self):
        a, b = Position("a", self.bond, .05, 2), Position("b", Bond(1000, .06, 10, 1), .04, 3)
        summary = Portfolio((a, b)).summary()
        ra, rb = bond_risk(a.bond, a.yield_rate), bond_risk(b.bond, b.yield_rate)
        wa, wb = 2 * ra.price, 3 * rb.price
        self.assertAlmostEqual(summary["modified_duration"], (wa * ra.modified_duration + wb * rb.modified_duration) / (wa + wb))
        self.assertAlmostEqual(summary["convexity"], (wa * ra.convexity + wb * rb.convexity) / (wa + wb))

    def test_zero_net_value_returns_none_for_ratios(self):
        short = Position("offset", self.bond, .05, -10)
        summary = Portfolio((self.long, short)).summary()
        self.assertEqual(summary["net_market_value"], 0)
        self.assertEqual(summary["dv01_analytical"], 0)
        for key in ("modified_duration", "macaulay_duration", "convexity"):
            self.assertIsNone(summary[key])

    def test_near_zero_net_value(self):
        summary = Portfolio((self.long, Position("offset", self.bond, .05, -10 + 1e-12))).summary()
        self.assertIsNone(summary["modified_duration"])

    def test_empty_portfolio(self):
        summary = Portfolio(()).summary()
        self.assertEqual(summary["dv01_analytical"], 0)
        self.assertIsNone(summary["modified_duration"])

    def test_immutable_sequence(self):
        source = [self.long]
        book = Portfolio(source)
        source.clear()
        self.assertEqual(len(book.positions), 1)

    def test_duplicates_rejected(self):
        with self.assertRaises(ValueError):
            Portfolio((self.long, self.long))

    def test_bad_position(self):
        for name, y, q in [("", .05, 1), (" ", .05, 1), ("x", math.nan, 1), ("x", .05, math.inf), ("x", .05, True)]:
            with self.subTest(name=name, y=y, q=q), self.assertRaises(ValueError):
                Position(name, self.bond, y, q)

    def test_maturity_dv01_adds_to_total(self):
        book = Portfolio((self.long, self.short, Position("10Y", Bond(1000, .05, 10), .05, 2)))
        self.assertAlmostEqual(sum(book.maturity_dv01().values()), book.summary()["dv01_analytical"])


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.book = Portfolio((Position("2Y", Bond(1000, .04, 2), .05, 10),
                               Position("10Y", Bond(1000, .04, 10), .05, -3)))

    def test_interpolation_and_flat_endpoints(self):
        shock = YieldShock("twist", ((2, -50), (10, 30)))
        for t, expected in [(1, -50), (2, -50), (6, -10), (10, 30), (30, 30)]:
            self.assertEqual(shock.at(t), expected)

    def test_parallel_shock_is_constant(self):
        shock = YieldShock.parallel("parallel", 25)
        for t in (.5, 2, 30):
            self.assertEqual(shock.at(t), 25)

    def test_no_change_pnl(self):
        result = analyze_scenario(self.book, YieldShock.parallel("zero", 0))
        for key in ("full_repricing_pnl", "linear_pnl", "duration_convexity_pnl", "linear_error"):
            self.assertEqual(result["totals"][key], 0)

    def test_nonparallel_uses_position_shocks(self):
        result = analyze_scenario(self.book, YieldShock("twist", ((2, -50), (10, 25))))
        expected = sum(p.quantity * (p.bond.price(p.yield_rate + s / 10000) - p.bond.price(p.yield_rate))
                       for p, s in zip(self.book.positions, (-50, 25)))
        self.assertAlmostEqual(result["totals"]["full_repricing_pnl"], expected)
        self.assertEqual([r["shock_bps"] for r in result["positions"]], [-50, 25])

    def test_parallel_linear_equals_negative_dv01_times_bps(self):
        result = analyze_scenario(self.book, YieldShock.parallel("up", 25))
        self.assertAlmostEqual(result["totals"]["linear_pnl"], -25 * self.book.summary()["dv01_analytical"])

    def test_short_pnl_reverses_long(self):
        p = self.book.positions[0]
        short = Position("short", p.bond, p.yield_rate, -p.quantity)
        shock = YieldShock.parallel("up", 100)
        long_pnl = analyze_scenario(Portfolio((p,)), shock)["totals"]["full_repricing_pnl"]
        short_pnl = analyze_scenario(Portfolio((short,)), shock)["totals"]["full_repricing_pnl"]
        self.assertAlmostEqual(short_pnl, -long_pnl)

    def test_pnl_and_error_reconcile(self):
        t = analyze_scenario(self.book, YieldShock.parallel("up", 100))["totals"]
        self.assertAlmostEqual(t["shocked_market_value"] - t["base_market_value"], t["full_repricing_pnl"])
        self.assertAlmostEqual(t["linear_error"], t["linear_pnl"] - t["full_repricing_pnl"])
        self.assertAlmostEqual(t["duration_convexity_error"], t["duration_convexity_pnl"] - t["full_repricing_pnl"])

    def test_invalid_nodes(self):
        for nodes in (None, "bad", (None,), (2,), (), ((0, 1),), ((2, 0), (2, 1)), ((10, 0), (2, 0)), ((2, math.nan),), ((2, 0, 1),)):
            with self.subTest(nodes=nodes), self.assertRaises(ValueError):
                YieldShock("bad", nodes)
        with self.assertRaises(ValueError):
            YieldShock.parallel("", 25)
        with self.assertRaises(ValueError):
            YieldShock.parallel("up", 25).at(-1)

    def test_invalid_shocked_yield_has_context(self):
        with self.assertRaisesRegex(ValueError, "Scenario 'invalid', position '2Y'"):
            analyze_scenario(self.book, YieldShock.parallel("invalid", -21000))


class HedgeTests(unittest.TestCase):
    def setUp(self):
        self.book = Portfolio((Position("2Y", Bond(1000, .04, 2), .05, 100),))
        self.hedge = Bond(1000, .04, 10)

    def test_fractional_hedge_reaches_target(self):
        h = size_dv01_hedge(self.book, self.hedge, .05)
        self.assertLess(h.executed_quantity, 0)
        self.assertAlmostEqual(h.residual_dv01, 0, places=10)
        hedged = Portfolio(self.book.positions + (h.position,))
        self.assertAlmostEqual(hedged.summary()["dv01_analytical"], 0, places=10)

    def test_nonzero_target(self):
        h = size_dv01_hedge(self.book, self.hedge, .05, target_dv01=10)
        self.assertAlmostEqual(h.residual_dv01, 10)

    def test_short_book_requires_long_hedge(self):
        p = self.book.positions[0]
        book = Portfolio((Position("short", p.bond, p.yield_rate, -100),))
        self.assertGreater(size_dv01_hedge(book, self.hedge, .05).executed_quantity, 0)

    def test_lot_rounding_residual_bound(self):
        h = size_dv01_hedge(self.book, self.hedge, .05, lot_size=10)
        self.assertEqual(h.executed_quantity % 10, 0)
        self.assertLessEqual(abs(h.residual_dv01), 5 * h.hedge_unit_dv01 + 1e-12)

    def test_half_lot_rounds_away_from_zero(self):
        bond = self.hedge
        for q in (-2.5, 2.5):
            book = Portfolio((Position("p", bond, .05, q),))
            h = size_dv01_hedge(book, bond, .05, lot_size=1)
            self.assertEqual(h.executed_quantity, -math.copysign(3, q))

    def test_neutrality_does_not_remove_curve_or_convexity_risk(self):
        h = size_dv01_hedge(self.book, self.hedge, .05)
        hedged = Portfolio(self.book.positions + (h.position,))
        parallel = analyze_scenario(hedged, YieldShock.parallel("parallel", 100))["totals"]
        twist = analyze_scenario(hedged, YieldShock("twist", ((2, -50), (10, 50))))["totals"]
        self.assertAlmostEqual(parallel["linear_pnl"], 0, places=8)
        self.assertGreater(abs(parallel["full_repricing_pnl"]), 1)
        self.assertGreater(abs(twist["full_repricing_pnl"]), 100)

    def test_invalid_hedge_parameters(self):
        for lot in (0, -1, math.nan, True):
            with self.subTest(lot=lot), self.assertRaises(ValueError):
                size_dv01_hedge(self.book, self.hedge, .05, lot_size=lot)
        with self.assertRaises(ValueError):
            size_dv01_hedge(self.book, self.hedge, .05, target_dv01=math.inf)
        with self.assertRaises(ValueError):
            size_dv01_hedge(self.book, self.hedge, .05, name="2Y")


if __name__ == "__main__":
    unittest.main()
