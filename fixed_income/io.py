"""Strict, readable example-data loading and portable report export."""

import csv
import json
from pathlib import Path
from .bond import Bond
from .portfolio import Portfolio, Position
from .scenarios import YieldShock

DATA_DIR = Path(__file__).resolve().parent / "data"


def load_portfolio(path: str | Path = DATA_DIR / "portfolio.csv") -> Portfolio:
    required = {"name", "face_value", "coupon_rate", "maturity_years", "frequency", "yield_rate", "notional"}
    positions = []
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if len(reader.fieldnames or []) != len(required) or set(reader.fieldnames or []) != required:
            raise ValueError(f"Portfolio CSV columns must be exactly: {', '.join(sorted(required))}")
        for line, row in enumerate(reader, start=2):
            try:
                if None in row:
                    raise ValueError("Too many fields")
                face = float(row["face_value"])
                bond = Bond(face, float(row["coupon_rate"]), float(row["maturity_years"]), int(row["frequency"]))
                positions.append(Position(row["name"], bond, float(row["yield_rate"]), float(row["notional"]) / face))
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"Portfolio CSV line {line}: {exc}") from exc
    if not positions:
        raise ValueError("Portfolio CSV must contain at least one position")
    return Portfolio(tuple(positions))


def load_scenarios(path: str | Path = DATA_DIR / "scenarios.json") -> tuple[YieldShock, ...]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("data_type") != "hypothetical":
        raise ValueError("Scenario file must label data_type as hypothetical")
    items = data.get("scenarios")
    if not isinstance(items, list) or not items:
        raise ValueError("Scenario file needs a nonempty scenarios list")
    shocks = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {"name", "nodes"}:
            raise ValueError("Each scenario must have exactly name and nodes")
        shocks.append(YieldShock(item["name"], item["nodes"]))
    if len({s.name for s in shocks}) != len(shocks):
        raise ValueError("Scenario names must be unique")
    return tuple(shocks)


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
