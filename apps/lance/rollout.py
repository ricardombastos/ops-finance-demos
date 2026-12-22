"""New hotel group: can we promise this group a date?

A deliberately small model. Every input is a slider in the app and every figure in the memo comes
from the result, so the reader can trace it.

Assumptions (also shown in the app):
- Install crews travel in pairs and a pair finishes 8 hotels a month (two a week).
- Hotels that already signed and are waiting go first.
- Each install costs $3,000 in crew time and travel.
- A hotel is billed from the month it goes live, and vendor costs keep their current share of revenue.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from engine.rules import fmt

HOTELS_PER_PAIR_MONTH = 8
WEEKS_PER_MONTH = 52 / 12
INSTALL_COST = 3_000
MOST_PAIRS = 4


@dataclass(frozen=True)
class Group:
    name: str
    hotels: int
    monthly_price: float
    promised_weeks: int
    pairs: int = 1
    waiting: int = 0
    vendor_share: float = 0.0


@dataclass(frozen=True)
class Plan:
    on_time: int
    weeks: float
    weeks_by_pairs: dict[int, float]
    pairs_needed: int
    monthly_revenue: float
    install_cost: float
    months_to_earn_back: float
    hotels: int
    promised_weeks: int


PRESETS = [
    Group("Regional group", 12, 3_300.0, 6),
    Group("Single owner", 4, 3_600.0, 6),
    Group("National group", 40, 2_900.0, 8),
]


def _weeks(hotels: int, pairs: int) -> float:
    return hotels / (pairs * HOTELS_PER_PAIR_MONTH / WEEKS_PER_MONTH)


def plan(group: Group) -> Plan:
    queue = group.waiting + group.hotels
    installed = math.floor(group.promised_weeks * group.pairs * HOTELS_PER_PAIR_MONTH / WEEKS_PER_MONTH + 1e-9)
    margin = group.monthly_price * (1 - group.vendor_share)
    return Plan(
        on_time=min(max(installed - group.waiting, 0), group.hotels),
        weeks=_weeks(queue, group.pairs),
        weeks_by_pairs={pairs: _weeks(queue, pairs) for pairs in range(1, MOST_PAIRS + 1)},
        pairs_needed=math.ceil(_weeks(queue, 1) / group.promised_weeks - 1e-9),
        monthly_revenue=group.hotels * group.monthly_price,
        install_cost=group.hotels * INSTALL_COST,
        months_to_earn_back=INSTALL_COST / margin,
        hotels=group.hotels,
        promised_weeks=group.promised_weeks,
    )


def verdict(result: Plan) -> str:
    if result.on_time == result.hotels:
        return "Commit"
    if result.on_time * 2 >= result.hotels:
        return "Phase it"
    return "Move the date"


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def draft_memo(group: Group, result: Plan) -> str:
    call = verdict(result)
    left = group.hotels - result.on_time
    done = math.ceil(result.weeks - 1e-9)
    one = group.hotels == 1
    if result.on_time:
        missed = f"Only {result.on_time} of {group.hotels} would be live by week {group.promised_weeks}. The rest need until week {done}."
    elif one:
        missed = f"The hotel would not be live by week {group.promised_weeks}. It needs until week {done}."
    else:
        missed = f"None of the {group.hotels} hotels would be live by week {group.promised_weeks}. They need until week {done}."
    everyone = "The hotel" if one else f"All {group.hotels} hotels"
    reasons = {
        "Commit": f"{everyone} can be live by week {done}, inside the {group.promised_weeks}-week promise.",
        "Phase it": f"Promise {_count(result.on_time, 'hotel')} by week {group.promised_weeks} and the other {left} by week {done}.",
        "Move the date": missed,
    }
    if call == "Commit":
        next_step = "Test each hotel's phone line this week, so an older system does not use up the spare time."
    else:
        next_step = (f"{_count(result.pairs_needed, 'install pair')} would make the date. Get a price for the extra crew "
                     "before the call with the group.")
    return "\n".join([
        f"# {group.name}, {_count(group.hotels, 'hotel')}",
        "",
        "## Recommendation",
        f"**{call}.** {reasons[call]}",
        "",
        "## Installs",
        f"- Live by week {group.promised_weeks}: {result.on_time} of {group.hotels}.",
        f"- {_count(group.pairs, 'install pair')} at {HOTELS_PER_PAIR_MONTH} hotels a month{' each' if group.pairs > 1 else ''}. Hotels already waiting go first: {group.waiting}.",
        "",
        "## Money",
        f"- Adds {fmt(result.monthly_revenue, 'usd')} a month once every hotel is live.",
        f"- Installs cost {fmt(result.install_cost, 'usd')}. Each hotel earns back its own in {result.months_to_earn_back:.1f} months.",
        "",
        "## Next step",
        next_step,
        "",
        "_Drafted from the inputs above. All figures are illustrative._",
    ])
