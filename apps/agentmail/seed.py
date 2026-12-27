"""Fictional sample data for the AgentMail demo.

Nothing here is AgentMail's data. Plan prices and limits are the public ones. Customers, their usage and the support
time they take are made up.

With stories=True two problems are planted: attachments that pile up under unlimited storage, and the December cut in
the price of an extra inbox, which makes Developer the cheaper plan for many Startup customers.
With stories=False attachments stay small, the inbox price never moves, and no rule should fire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from apps.agentmail.pricing import BEFORE_DECEMBER, NOW, UNIT_COSTS, Prices, bill

MONTHS = pd.to_datetime([f"2026-{month:02d}-26" for month in range(1, 13)])  # a billing month closes on the 26th
KB = 1e-6  # in GB

# type: customers, plan, needs the SOC 2 report, then ranges for inboxes, domains, seats, emails sent, emails received,
# size of a received email in KB, and support minutes a month
TYPES = {
    "Sales outreach": (24, "Startup", 0, (110, 260), (40, 170), (3, 10), (130_000, 260_000), (12_000, 30_000), 30, (4, 22)),
    "Support desks": (22, "Startup", 0, (30, 110), (5, 40), (4, 10), (95_000, 145_000), (90_000, 150_000), 90, (8, 34)),
    "Inbox per user": (28, "Startup", 0, (92, 178), (1, 9), (2, 6), (3_000, 42_000), (6_000, 16_000), 25, (4, 24)),
    "Document intake": (14, "Startup", 1, (20, 90), (2, 20), (3, 9), (4_000, 12_000), (14_000, 30_000), 2_600, (8, 30)),
    "Solo builders": (64, "Developer", 0, (3, 18), (1, 6), (1, 2), (800, 9_000), (1_000, 9_000), 40, (0, 11)),
    "Free accounts": (320, "Free", 0, (1, 3), (0, 1), (1, 1), (50, 2_400), (100, 2_500), 40, (0, 0)),
}
HEAVY = {3: 5.7, 8: 4.4}  # story: two document customers receive far more than the rest
MONTHS_STORED_BEFORE = 5   # mail that was already there in January


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    accounts, usage, invoices, prices = [], [], [], []
    for month in MONTHS:
        price = _prices(month, stories)
        plan = price.developer
        prices.append((month, plan.base, plan.inboxes, plan.domains, plan.sends, plan.seats, 10, price.inbox, price.domain, price.sends_1000, price.seat))
    for kind, (count, plan, soc2, *ranges, size, minutes) in TYPES.items():
        for number in range(1, count + 1):
            name = f"{kind} {number:02d}"
            inboxes, domains, seats, sent, received = (rng.uniform(*limits) for limits in ranges)
            weight = 1.0
            if kind == "Document intake":
                size = 2_600 if stories else 350
                weight = HEAVY.get(number, 1.0) if stories else 1.0
            support = rng.uniform(*minutes)
            if kind == "Solo builders" and number % 9 == 0:
                support += 18  # a few people on the smallest plan ask a lot
            accounts.append((name, kind, soc2))
            stored = received * weight * size * KB * MONTHS_STORED_BEFORE
            for position, month in enumerate(MONTHS):
                grown = 1 - 0.006 * (len(MONTHS) - 1 - position)  # use grows a little each month
                wobble = rng.normal(1, 0.02)
                sent_now, received_now = round(sent * grown * wobble), round(received * weight * grown * wobble)
                gb_received = received_now * size * KB
                stored += gb_received
                usage.append((month, name, plan, max(round(inboxes * grown), 1), round(domains), round(seats), sent_now, received_now,
                              round(sent_now * 30 * KB, 3), round(gb_received, 3), round(stored, 3), round(support * wobble, 1)))
    use = pd.DataFrame(usage, columns=["month", "account", "plan", "inboxes", "domains", "seats", "sent", "received",
                                       "gb_sent", "gb_received", "gb_stored", "support_minutes"])
    for (month, plan), rows in use.groupby(["month", "plan"]):
        price = _prices(month, stories)
        amounts = np.zeros(len(rows)) if plan == "Free" else bill(price.startup if plan == "Startup" else price.developer, rows, price)
        invoices += list(zip(rows["month"], rows["account"], amounts))
    return {
        "accounts": pd.DataFrame(accounts, columns=["account", "customer_type", "needs_soc2"]),
        "usage": use,
        "invoices": pd.DataFrame(invoices, columns=["month", "account", "amount"]),
        "unit_costs": pd.DataFrame([UNIT_COSTS]),
        "developer_prices": pd.DataFrame(prices, columns=["month", "base", "inboxes", "domains", "sends", "seats", "gb_stored",
                                                          "extra_inbox", "extra_domain", "extra_sends_1000", "extra_seat"]),
    }


def _prices(month: pd.Timestamp, stories: bool) -> Prices:
    return NOW if stories and month == MONTHS[-1] else BEFORE_DECEMBER
