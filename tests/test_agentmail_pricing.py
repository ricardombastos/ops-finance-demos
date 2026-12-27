"""The price math, checked against AgentMail's own published examples and against a separate calculation."""
import numpy as np
import pandas as pd
import pytest

from apps.agentmail.pricing import BEFORE_DECEMBER, NOW, Book, bill, card_fee, usage_cost
from apps.agentmail.seed import build_tables


def use(**given) -> pd.DataFrame:
    return pd.DataFrame([{"account": "One", "plan": "Startup", "needs_soc2": 0, "inboxes": 1, "domains": 1, "seats": 1, "sent": 0, "received": 0,
                          "gb_sent": 0.0, "gb_received": 0.0, "gb_stored": 0.0, "support_minutes": 0.0, **given}])


def test_the_two_examples_in_agentmails_own_post():
    """Developer with 15 inboxes and one extra domain is $27. Startup with 175,000 sends is $250."""
    assert bill(NOW.developer, use(inboxes=15, domains=11), NOW)[0] == 27
    assert bill(NOW.startup, use(sent=175_000), NOW)[0] == 250


def test_sends_are_sold_in_whole_blocks():
    assert bill(NOW.developer, use(sent=10_001), NOW)[0] == 22


def test_at_two_dollars_startup_wins_past_a_hundred_inboxes_and_at_one_it_never_does():
    both = lambda inboxes, prices: (bill(prices.developer, use(inboxes=inboxes), prices)[0], bill(prices.startup, use(inboxes=inboxes), prices)[0])
    assert both(100, BEFORE_DECEMBER) == (200, 200)
    assert both(101, BEFORE_DECEMBER)[0] > both(101, BEFORE_DECEMBER)[1]
    assert all(developer < startup for developer, startup in (both(count, NOW) for count in range(1, 3000)))


def test_cost_by_hand():
    row = use(sent=100_000, gb_sent=3, received=50_000, gb_received=10, gb_stored=100, support_minutes=5)
    assert usage_cost(row)[0] == pytest.approx(10 + 0.36 + 5 + 3.516 + 2.3 + 5)
    assert card_fee(np.array([0.0, 200.0])) == pytest.approx([0, 7.5])


def test_a_customer_who_switches_and_one_who_leaves():
    rows = Book(use(inboxes=100), np.array([200.0]))
    assert rows.reprice(NOW).outcome(switch=1, leave=0.5).revenue == pytest.approx(110 - 200)
    assert rows.reprice(NOW, 50).outcome(switch=1, leave=0.5).revenue == 0          # the ceiling keeps it on Startup
    dearer = rows.reprice(NOW.moved(startup=300), 50).outcome(switch=1, leave=0.5)  # half as much again, so a quarter leave
    assert dearer.left == pytest.approx(0.25) and dearer.revenue == pytest.approx(0.75 * 300 - 200)


@pytest.mark.parametrize("limit", [{"needs_soc2": 1}, {"gb_stored": 10.5}])
def test_developer_is_not_offered_where_it_does_not_fit(limit):
    assert not Book(use(inboxes=100, **limit), np.array([200.0])).cheaper_on_developer(NOW).any()


def test_the_fast_totals_match_one_customer_at_a_time():
    tables = build_tables()
    rows = tables["usage"].merge(tables["accounts"], on="account").merge(tables["invoices"], on=["month", "account"])
    rows = rows[(rows["month"] == rows["month"].max()) & (rows["amount"] > 0)].reset_index(drop=True)
    prices, ceiling, switch, leave = NOW.moved(inbox=1.5, startup=225), 100, 0.75, 0.5
    profit = left = 0.0
    for row in rows.itertuples():
        one = rows.loc[[row.Index]]
        cost = usage_cost(one)[0]
        developer, startup = bill(prices.developer, one, prices)[0], bill(prices.startup, one, prices)[0]
        stay, other = (startup, developer) if row.plan == "Startup" else (developer, startup)
        allowed = row.plan == "Developer" or (not row.needs_soc2 and row.gb_stored <= 10 and row.inboxes <= ceiling)
        share = switch if allowed and other < stay else 0
        for amount, weight in ((stay, 1 - share), (other, share)):
            gone = min(max(leave * (amount / row.amount - 1), 0), 1)
            profit += weight * (1 - gone) * (amount - amount * 0.036 - 0.30 - cost)
            left += weight * gone
        profit -= row.amount - row.amount * 0.036 - 0.30 - cost
    found = Book(rows, rows["amount"].to_numpy()).reprice(prices, ceiling).outcome(switch, leave)
    assert found.profit == pytest.approx(profit) and found.left == pytest.approx(left)
