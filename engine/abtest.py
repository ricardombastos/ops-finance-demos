"""Is an A/B result strong enough to act on: a fair split, enough visitors, and a difference that is more than luck.

The kit has the same math in kit/src/math/abtest.ts, so its sliders answer at once. tests/parity.py holds worked
examples that both versions must match.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

Z_95 = 1.959964
Z_POWER_80 = 0.841621
BROKEN_SPLIT = 0.001  # below this chance, an uneven split is a fault and not luck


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
