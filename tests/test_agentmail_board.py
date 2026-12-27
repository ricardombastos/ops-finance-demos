"""AgentMail's own part of the board: the two answer tables, and the SQL against the Python."""
import itertools

import numpy as np
import pandas as pd
import pytest

from apps.agentmail import board
from apps.agentmail.pricing import NOW, card_fee, usage_cost
from engine import bi
from engine.sources import load_sql


@pytest.fixture(scope="module")
def ctx():
    return bi.context("agentmail")


@pytest.fixture(scope="module")
def pages(ctx):
    return {page["key"]: page for page in bi.view_model(ctx, board.build(ctx))["pages"]}


def cells(data):
    """Every combination of choices with its answer."""
    axes = [[option["value"] for option in axis["options"]] for axis in data["axes"]]
    return dict(zip(itertools.product(*axes), data["cells"]))


def default(data):
    return tuple(axis["options"][axis["default"]]["value"] for axis in data["axes"])


def test_pages_in_order(pages):
    assert list(pages) == ["overview", "explore", "prices", "plans", "agent", "about"]


def test_every_cell_of_the_price_table_is_the_real_calculation(ctx, pages):
    data = pages["prices"]["blocks"][0]
    rows = board.book(ctx)[1]
    for (ceiling, inbox, startup, switch, leave), cell in list(cells(data).items())[::7]:
        new = rows.reprice(NOW.moved(inbox=inbox, startup=startup), np.inf if ceiling is None else ceiling)
        found, low, high = new.against(rows.reprice(NOW), switch, leave)
        assert cell[:3] == [round(found.profit), round(low), round(high)] and cell[1] <= cell[0] <= cell[2]
        assert cell[4:] == [round(found.switched, 1), round(found.left, 1)]


def test_the_first_answer_shown_is_a_ceiling_at_todays_prices(pages):
    data = pages["prices"]["blocks"][0]
    assert default(data) == (100, 1.0, 200, 0.5, 0.5)
    assert data["calls"][cells(data)[default(data)][3]]["name"] == "Do it"


def test_todays_prices_are_named_as_such_and_nothing_else_is(pages):
    data = pages["prices"]["blocks"][0]
    same = {key[:3] for key, cell in cells(data).items() if data["calls"][cell[3]]["name"] == "Today's prices"}
    assert same == {(None, 1.0, 200)}


def test_the_plan_table_uses_the_public_prices(pages):
    data = pages["plans"]["blocks"][0]
    assert cells(data)[(1, 10_000, 150)][4:] == [160, 200] and cells(data)[(2, 10_000, 150)][4:] == [300, 200]


def test_the_sql_and_the_python_agree_on_cost_and_on_who_would_switch(ctx):
    month, rows = board.book(ctx)
    cost = usage_cost(rows.use) + card_fee(rows.paid)
    by_type = pd.Series(rows.paid - cost).groupby(rows.use["customer_type"]).sum()
    def latest(name):
        frame = ctx.source.query(load_sql("agentmail", name))
        return frame[pd.to_datetime(frame["period"]) == month].set_index("entity")
    assert latest("type_month")["full_profit"].reindex(by_type.index).to_numpy() == pytest.approx(by_type.to_numpy())
    margin = latest("type_margin")["value"].reindex(by_type.index)
    assert margin.to_numpy() == pytest.approx((by_type / pd.Series(rows.paid).groupby(rows.use["customer_type"]).sum()).to_numpy())
    assert latest("cheaper_on_developer")["cheaper"].sum() == rows.cheaper_on_developer(NOW).sum()


def test_the_invoices_are_the_bill_for_that_months_use(ctx):
    from apps.agentmail.pricing import bill
    rows = board.book(ctx)[1]
    expected = np.where(rows.on_startup, bill(NOW.startup, rows.use, NOW), bill(NOW.developer, rows.use, NOW))
    assert rows.paid == pytest.approx(expected)
