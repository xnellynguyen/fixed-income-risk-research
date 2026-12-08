import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from fixed_income.io import DATA_DIR, load_portfolio, load_scenarios
from fixed_income.main import run_analysis


class InputOutputTests(unittest.TestCase):
    def test_example_input_totals(self):
        book = load_portfolio()
        self.assertEqual(len(book.positions), 4)
        self.assertEqual(sum(p.notional for p in book.positions), 50_000_000)
        self.assertEqual(len(load_scenarios()), 8)

    def test_signed_notional_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            path.write_text("name,face_value,coupon_rate,maturity_years,frequency,yield_rate,notional\nshort,1000,.04,5,2,.05,-2000\n", encoding="utf-8")
            p = load_portfolio(path).positions[0]
            self.assertEqual(p.quantity, -2)
            self.assertEqual(p.notional, -2000)

    def test_csv_bad_header_empty_and_invalid_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            for content in ("name,wrong\na,1\n", (DATA_DIR / "portfolio.csv").read_text().splitlines()[0] + "\n",
                            "name,face_value,coupon_rate,maturity_years,frequency,yield_rate,notional\nbad,0,.04,5,2,.05,1000\n"):
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    load_portfolio(path)

    def test_scenario_requires_hypothetical_label_and_unique_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for data in ({"data_type": "live", "scenarios": []}, {"data_type": "hypothetical", "scenarios": []},
                         {"data_type": "hypothetical", "scenarios": [{"name": "x", "nodes": [[2, 25]]}] * 2}):
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.subTest(data=data), self.assertRaises(ValueError):
                    load_scenarios(path)

    def test_report_export_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            report = run_analysis(load_portfolio(), load_scenarios(), out)
            saved = json.loads((out / "report.json").read_text())
            self.assertEqual(saved["metadata"]["data_type"], "hypothetical")
            self.assertEqual(saved["portfolio_before"], report["portfolio_before"])
            self.assertAlmostEqual(saved["portfolio_after"]["dv01_analytical"], 0, places=8)
            with (out / "scenario_totals.csv").open(newline="") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 16)
            with (out / "scenario_positions.csv").open(newline="") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 72)
            with (out / "parallel_sweep.csv").open(newline="") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 41)

    def test_cli_module_and_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            for entry in ([sys.executable, "-m", "fixed_income"], [sys.executable, "main.py"]):
                result = subprocess.run(entry + ["--output", tmp], text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("HYPOTHETICAL DATA", result.stdout)
                self.assertTrue((Path(tmp) / "report.json").exists())

    def test_cli_bad_input_is_actionable(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing.csv")
            result = subprocess.run([sys.executable, "-m", "fixed_income", "--portfolio", missing], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Error:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_cli_lot_rounding(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, "-m", "fixed_income", "--lot-size", "1", "--output", tmp],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads((Path(tmp) / "report.json").read_text())
            self.assertEqual(report["hedge"]["executed_quantity"], -40955)
            self.assertLess(abs(report["hedge"]["residual_dv01"]), report["hedge"]["hedge_unit_dv01"] / 2)


if __name__ == "__main__":
    unittest.main()
