"""The math behind the budget and cost screens. No page code here, so every number can be tested by itself.

Budget: what happens to paying users and first-payment revenue when money moves between channels.
Cost: which step (ad price, ad, page, product) changed the cost of a paying user.
The A/B math is shared by every demo and lives in engine/abtest.py. Only the example tests are here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from engine.abtest import Z_95, Test


# ---------- next dollar ----------

@dataclass(frozen=True)
class Channel:
    name: str
    spend: float
    revenue: float  # each payment counted once
    squares: float  # sum of squared payment amounts, for the range
    payers: int
    reported: float  # revenue as the reports show it

    @property
    def value(self) -> float:
        return self.revenue / self.spend

    @property
    def reported_value(self) -> float:
        return self.reported / self.spend

    def range_95(self) -> tuple[float, float]:
        """Where the return could sit by luck alone: a sum of payments whose number and size both vary."""
        half = Z_95 * math.sqrt(self.squares) / self.spend
        return max(self.value - half, 0.0), self.value + half


@dataclass(frozen=True)
class Move:
    amount: float
    payers: float
    revenue: float
    low: float  # 95% range of the revenue change
    high: float


def move_budget(source: Channel, target: Channel, amount: float, fade: float) -> Move:
    """Results grow with spend to the power `fade`: at 1.0 each new dollar works as well as the last one,
    at 0.5 doubling the budget brings about 41% more."""
    gained = (1 + amount / target.spend) ** fade - 1
    lost = 1 - (1 - amount / source.spend) ** fade
    revenue = target.revenue * gained - source.revenue * lost
    half = Z_95 * math.sqrt(target.squares * gained**2 + source.squares * lost**2)
    return Move(amount, target.payers * gained - source.payers * lost, revenue, revenue - half, revenue + half)


def move_verdict(move: Move) -> str:
    if move.low > 0:
        return "Move it"
    if move.revenue > 0:
        return "Test it first"
    return "Leave it"


# ---------- diagnose ----------

STEPS = {
    "view_price": ("Ad price", "Price of 1,000 views"),
    "click_rate": ("The ad", "Clicks per 1,000 views"),
    "signup_rate": ("The page", "Visits that sign up"),
    "paid_rate": ("The product", "Sign-ups that pay"),
}
STEADY = 0.05  # a cost change under 5% is treated as nothing to explain


@dataclass(frozen=True)
class Diagnosis:
    before: float
    after: float
    effects: dict[str, float]  # dollars each step added to the cost of one paying user; they sum to the change
    cause: str | None

    @property
    def change(self) -> float:
        return self.after - self.before


def diagnose(before: dict[str, float], after: dict[str, float]) -> Diagnosis:
    """Splits the change in cost per paying user into its four steps, with nothing left over.

    Cost is a product of the steps, so their logs add up. Each step's share of the log change is its
    share of the dollar change.
    """
    signs = {"view_price": 1, "click_rate": -1, "signup_rate": -1, "paid_rate": -1}

    def cost(step: dict[str, float]) -> float:
        return step["view_price"] / (step["click_rate"] * step["signup_rate"] * step["paid_rate"])

    start, end = cost(before), cost(after)
    logs = {name: sign * math.log(after[name] / before[name]) for name, sign in signs.items()}
    total = math.log(end / start)
    dollars_per_log = (end - start) / total if abs(total) > 1e-12 else start
    effects = {name: value * dollars_per_log for name, value in logs.items()}
    moved = abs(end / start - 1) >= STEADY
    cause = max(effects, key=lambda name: effects[name] * math.copysign(1, end - start)) if moved else None
    return Diagnosis(start, end, effects, cause)


# ---------- A/B check ----------

TESTS = [
    Test("Looks finished", 14_200, 14_310, 0.110, 0.124),
    Test("Early lead", 3_100, 3_080, 0.110, 0.132),
    Test("Uneven split", 14_800, 13_900, 0.110, 0.124),
]
