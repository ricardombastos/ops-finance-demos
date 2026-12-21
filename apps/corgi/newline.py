"""New-line evaluation: what a new insurance line would take and return over three years.

A deliberately small model. Every input is a slider in the app and every figure in the memo
comes from the result, so the reader can trace it.

Assumptions (also shown in the app):
- Written premium ramps on an S-curve to the target share of the market.
- A 12-month policy earns one twelfth of its premium each month.
- The reinsurer takes the ceded share of premium and losses and pays back the same expense
  ratio on what it takes (a ceding commission), so expenses are net of that.
- Expenses are recognized as premium is earned, so loss ratio plus expense ratio is the combined ratio.
- Pricing above market (rate index over 1.0) lowers the loss ratio in proportion.
- Capital needed is trailing-12-month net written premium over the carrier's limit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from engine.rules import fmt


@dataclass(frozen=True)
class LineParams:
    name: str
    carrier: str
    market_premium_usd: float
    target_share: float
    months_to_target: int
    rate_index: float
    expected_loss_ratio: float
    expense_ratio: float
    ceded_share: float
    launch_cost_usd: float
    max_premium_to_capital: float
    months: int = 36


@dataclass(frozen=True)
class LineResult:
    monthly: pd.DataFrame
    combined_ratio: float
    peak_capital_usd: float
    payback_month: int | None
    year3_written: float
    total_result: float


PRESETS = [
    LineParams("Restaurants on the admitted carrier in one new state", "Admitted carrier",
               400_000_000, 0.02, 18, 1.0, 0.55, 0.27, 0.30, 900_000, 2.5),
    LineParams("AI liability add-on for Series A startups", "Startup RRG",
               150_000_000, 0.04, 12, 1.05, 0.45, 0.24, 0.40, 600_000, 2.5),
    LineParams("Motor truck cargo in a new region", "Surplus-lines carrier",
               250_000_000, 0.03, 15, 0.95, 0.70, 0.30, 0.20, 900_000, 2.5),
]


def evaluate_line(p: LineParams) -> LineResult:
    month = np.arange(1, p.months + 1)
    steepness = 2 * math.log(99) / max(p.months_to_target, 1)
    ramp = 1 / (1 + np.exp(-steepness * (month - p.months_to_target / 2)))
    written = p.market_premium_usd * p.target_share / 12 * ramp * p.rate_index
    earned = np.array([written[max(0, i - 11): i + 1].sum() / 12 for i in range(p.months)])
    net_earned = earned * (1 - p.ceded_share)
    losses = net_earned * p.expected_loss_ratio / p.rate_index
    expenses = net_earned * p.expense_ratio
    launch = np.zeros(p.months)
    launch[0] = p.launch_cost_usd
    result = net_earned - losses - expenses - launch
    cumulative = np.cumsum(result)
    net_written_12m = np.array([written[max(0, i - 11): i + 1].sum() for i in range(p.months)]) * (1 - p.ceded_share)
    capital = net_written_12m / p.max_premium_to_capital

    monthly = pd.DataFrame({
        "month": month, "written": written, "earned": earned, "net_earned": net_earned, "losses": losses,
        "expenses": expenses, "launch_cost": launch, "underwriting_result": result,
        "cumulative_result": cumulative, "capital_needed": capital,
    })
    paid_back = np.flatnonzero(cumulative >= 0)
    return LineResult(
        monthly=monthly,
        combined_ratio=float((losses.sum() + expenses.sum()) / net_earned.sum()),
        peak_capital_usd=float(capital.max()),
        payback_month=int(paid_back[0]) + 1 if len(paid_back) and cumulative[-1] >= 0 else None,
        year3_written=float(written[-12:].sum()),
        total_result=float(cumulative[-1]),
    )


def verdict(r: LineResult) -> str:
    if r.combined_ratio >= 1:
        return "Do not launch"
    if r.payback_month is None:
        return "Hold"
    return "Launch"


def draft_memo(p: LineParams, r: LineResult) -> str:
    call = verdict(r)
    reasons = {
        "Launch": f"The line earns an underwriting profit and pays back its launch cost in month {r.payback_month}.",
        "Hold": f"The line is profitable to underwrite but does not pay back its launch cost within {p.months} months. "
                "Cut the launch budget or slow the ramp before committing.",
        "Do not launch": "At these assumptions the line loses money on every policy, so growth makes it worse.",
    }
    payback = f"month {r.payback_month}" if r.payback_month else f"not within {p.months} months"
    return "\n".join([
        f"# {p.name}",
        "",
        "## Recommendation",
        f"**{call}.** {reasons[call]}",
        "",
        "## Economics",
        f"- Market of {fmt(p.market_premium_usd, 'usd')} in premium, target share {fmt(p.target_share, 'pct')} "
        f"in {p.months_to_target} months.",
        f"- Written premium in year 3: {fmt(r.year3_written, 'usd')}.",
        f"- Expected loss ratio {fmt(p.expected_loss_ratio, 'pct')}, expense ratio {fmt(p.expense_ratio, 'pct')}, "
        f"combined ratio over {p.months} months {fmt(r.combined_ratio, 'pct')}.",
        f"- Cumulative underwriting result after {p.months} months: {fmt(r.total_result, 'usd')} "
        f"(after {fmt(p.launch_cost_usd, 'usd')} of launch cost). Payback: {payback}.",
        "",
        "## Capital",
        f"- Written on the {p.carrier}, with {fmt(p.ceded_share, 'pct')} ceded.",
        f"- Peak capital needed: {fmt(r.peak_capital_usd, 'usd')} at a {fmt(p.max_premium_to_capital, 'ratio')} "
        "premium-to-capital limit.",
        "",
        "## Risks",
        "- The loss ratio is an assumption until the first accident year develops.",
        "- Faster growth than planned raises the capital need before it raises profit.",
        "- Filings and licensing can move the start date.",
        "",
        "## Next step",
        "Confirm the rate filing timeline and test the loss ratio assumption against competitor filings.",
        "",
        "_Drafted from the model inputs. All figures are illustrative._",
    ])
