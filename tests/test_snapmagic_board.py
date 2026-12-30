"""The sums on Collections and Close, checked against a separate calculation."""
import pandas as pd
import pytest

from apps.snapmagic import board
from apps.snapmagic.finance import aging, cash_walk, open_invoices, seats
from apps.snapmagic.seed import build_tables
from engine import bi
from engine.registry import sample_source
from engine.sources import SampleDuckDB, load_sql

MONTH = pd.Timestamp("2026-12-31")


@pytest.fixture(scope="module")
def ctx():
    return bi.context("snapmagic")


@pytest.fixture(scope="module")
def pages(ctx):
    return {page["key"]: page for page in bi.view_model(ctx, board.build(ctx))["pages"]}


def one(pages, page, kind):
    return next(item for item in pages[page]["blocks"] if item["kind"] == kind)


def test_pages_in_order(pages):
    assert list(pages) == ["overview", "collections", "close", "explore", "agent", "about"]


def test_the_invoice_list_matches_the_sql_in_every_month():
    source = sample_source("snapmagic")
    frame = source.query(load_sql("snapmagic", "customer_month"))
    for row in frame.itertuples():
        mine = [item for item in open_invoices(source.tables["invoices"], row.period) if item.customer == row.entity]
        assert sum(item.left for item in mine) == pytest.approx(row.still_open)
        assert sum(item.left for item in mine if item.days_late) == pytest.approx(row.overdue)


def test_the_aging_report_holds_every_open_dollar_once(ctx, pages):
    rows = open_invoices(ctx.source.tables["invoices"], MONTH)
    table = one(pages, "overview", "table")
    assert sum(map(sum, aging(rows).values())) == pytest.approx(sum(item.left for item in rows))
    assert table["rows"][0]["name"] == "Distributor Heron" and table["rows"][0]["values"][-1] > 0


@pytest.mark.parametrize("late, age", [(0, "Not due"), (1, "1 to 30"), (30, "1 to 30"), (31, "31 to 60"), (60, "31 to 60"), (61, "Past 60")])
def test_an_invoice_changes_column_on_the_right_day(late, age):
    due = MONTH - pd.Timedelta(days=late)
    frame = pd.DataFrame([("I1", "A", due - pd.Timedelta(days=30), due, 100.0, pd.NaT, 0.0, None)],
                         columns=["invoice_id", "customer", "issued_date", "due_date", "amount", "paid_date", "paid_amount", "waiting_on"])
    assert [item.age for item in open_invoices(frame, MONTH)] == [age]


@pytest.mark.parametrize("stories", [True, False])
@pytest.mark.parametrize("seed", [7, 8, 9])
def test_the_cash_walk_ties_in_every_month(stories, seed):
    invoices = build_tables(seed=seed, stories=stories)["invoices"]
    for month in pd.date_range("2026-02-28", MONTH, freq="ME"):
        found = cash_walk(invoices, month)
        assert found.before + found.billed - found.received == pytest.approx(found.after)


def test_unused_seats_match_the_sql(ctx):
    row = ctx.source.query(load_sql("snapmagic", "software_cost")).iloc[-1]
    rows = seats(ctx.source.tables["software"], MONTH)
    assert rows["unused_cost"].sum() == pytest.approx(row["unused_cost"]) and rows["unused"].sum() == row["unused_seats"]


def test_the_seat_table_and_the_software_check_agree(pages):
    rows = one(pages, "close", "table")["rows"]
    check = next(item for item in one(pages, "close", "worklist")["items"] if item["name"] == "Software")
    assert all(paid - used == unused for paid, used, unused in (row["values"] for row in rows))
    assert check["status"] == f"{sum(row['values'][-1] for row in rows)} seats unused"


def test_the_close_checks_name_the_planted_problems(pages):
    items = {item["name"]: item for item in one(pages, "close", "worklist")["items"]}
    assert [item["tone"] for item in items.values()] == ["stop", "wait", "wait", "go"]
    assert "Supplier Cedar" in items["Customer work"]["why"] and "Sales" in items["Receipts"]["why"]


def test_every_result_is_what_the_lines_above_it_add_up_to(pages):
    for page in ("collections", "close"):
        for item in one(pages, page, "worklist")["items"]:
            facts = {line["label"]: line["value"] for line in item["facts"]}
            *_, last = item["facts"]
            first, second = item["facts"][:2]
            assert last["value"] == pytest.approx(first["value"] - second["value"]), (item["name"], facts)


def test_a_calm_month_says_so(monkeypatch):
    calm = SampleDuckDB(build_tables(stories=False))
    rows = open_invoices(calm.tables["invoices"], MONTH)
    assert board.close(calm.tables, MONTH)["title"] == "December is ready to close"
    assert board.aging_table(rows, MONTH)["title"] == "Nothing is more than 60 days late"
    assert board.collections([], MONTH)["items"] == [] and board.aging_table([], MONTH) is None


def test_uploaded_tables_give_the_same_pages(ctx, pages):
    """Dates and blanks have to survive a trip through CSV."""
    files = {name: frame.to_csv(index=False) for name, frame in ctx.source.tables.items()}
    uploaded = bi.context("snapmagic", {"source": "csv", "files": files})
    assert uploaded.source.name == "CSV upload" and uploaded.problem == ""
    again = {page["key"]: page for page in bi.view_model(uploaded, board.build(uploaded))["pages"]}
    assert again["collections"] == pages["collections"] and again["close"] == pages["close"]
