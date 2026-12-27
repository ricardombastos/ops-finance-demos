"""Worked examples that Python and the kit must agree on. Run this file to write them again: python -m tests.parity"""
import json
from dataclasses import asdict

from apps.pika.growth import TESTS
from engine.abtest import Test, read_test
from engine.bi import KIT_SOURCE
from engine.rules import fmt

FILE = KIT_SOURCE / "src" / "parity.json"
VALUES = [(0.4612, "pct"), (0.0, "pct"), (0.42401, "ratio"), (81092, "usd"), (26555, "usd"), (950, "usd"), (-1250, "usd"),
          (2_400_000, "usd"), (10.698, "rate"), (9.0, "rate"), (1359, "count"), (21, "days"), (1.5, "weeks"),
          (3.684, "price"), (0.5, "price"), (1250.5, "price"), (-4.2, "price")]


def cases() -> dict:
    tests = [*TESTS, Test("Level", 40_000, 40_000, 0.10, 0.10), Test("Worse", 30_000, 30_100, 0.12, 0.10)]
    return {
        "fmt": [[value, unit, fmt(value, unit)] for value, unit in VALUES],
        "abtest": [{"test": asdict(test), "lift": lift, "reading": {key: round(value, 9) if isinstance(value, float) else value
                    for key, value in asdict(read_test(test, lift)).items()}} for test in tests for lift in (0.05, 0.10, 0.25)],
    }


if __name__ == "__main__":
    FILE.write_text(json.dumps(cases(), indent=1) + "\n")
