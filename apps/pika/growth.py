"""The math behind the three Workspace screens. No page code here, so every number can be tested by itself.

Next dollar: what happens to paying users and first-payment revenue when budget moves between channels.
Diagnose: which step (ad price, ad, page, product) changed the cost of a paying user.
A/B check: is the split sound, is the sample big enough, is the difference more than luck.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

Z_95 = 1.959964
Z_POWER_80 = 0.841621
BROKEN_SPLIT = 0.001  # below this chance, an uneven split is a fault and not luck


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

@dataclass(frozen=True)
class Test:
    name: str
    visitors_a: int
    visitors_b: int
    rate_a: float
    rate_b: float


@dataclass(frozen=True)
class Reading:
    split_chance: float  # chance of a split this uneven when the tool really sends half to each
    lift: float  # B against A, relative
    low: float  # 95% range of the difference, in points
    high: float
    chance: float  # two-sided p-value
    needed: int  # visitors per version to see the smallest lift worth having
    verdict: str


TESTS = [
    Test("Looks finished", 14_200, 14_310, 0.110, 0.124),
    Test("Early lead", 3_100, 3_080, 0.110, 0.132),
    Test("Uneven split", 14_800, 13_900, 0.110, 0.124),
]


def visitors_needed(rate: float, lift: float) -> int:
    """Per version, for a 95% test that would catch this lift four times out of five."""
    other = rate * (1 + lift)
    spread = rate * (1 - rate) + other * (1 - other)
    return math.ceil((Z_95 + Z_POWER_80) ** 2 * spread / (other - rate) ** 2)


def read_test(test: Test, smallest_lift: float) -> Reading:
    a, b = test.visitors_a, test.visitors_b
    yes_a, yes_b = round(a * test.rate_a), round(b * test.rate_b)
    rate_a, rate_b = yes_a / a, yes_b / b
    split_chance = math.erfc(math.sqrt((a - b) ** 2 / (a + b) / 2))

    pooled = (yes_a + yes_b) / (a + b)
    z = (rate_b - rate_a) / math.sqrt(pooled * (1 - pooled) * (1 / a + 1 / b))
    chance = math.erfc(abs(z) / math.sqrt(2))
    half = Z_95 * math.sqrt(rate_a * (1 - rate_a) / a + rate_b * (1 - rate_b) / b)
    needed = visitors_needed(rate_a, smallest_lift)

    if split_chance < BROKEN_SPLIT:
        verdict = "Fix the split"
    elif min(a, b) < needed:
        verdict = "Keep running"
    elif chance >= 0.05:
        verdict = "No winner"
    else:
        verdict = "Ship B" if rate_b > rate_a else "Keep A"
    return Reading(split_chance, rate_b / rate_a - 1, rate_b - rate_a - half, rate_b - rate_a + half, chance, needed, verdict)
