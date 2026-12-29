"""HUD's own part of the board: bills to accrue, invoices to chase and payouts to check."""
import io
import json

import pandas as pd
import pytest

from apps.hud import board
from apps.hud.billing import FEE, bank_statement, check_payouts, match_bank, open_invoices
from engine import bi
from engine.sources import load_sql

CLOSING = pd.Timestamp("2026-11-30")


@pytest.fixture(scope="module")
def ctx():
    return bi.context("hud")


@pytest.fixture(scope="module")
def pages(ctx):
    return {page["key"]: page for page in bi.view_model(ctx, board.build(ctx))["pages"]}


def lists(pages, page) -> dict:
    return next(item for item in pages[page]["blocks"] if item["kind"] == "worklist")


def tables(invoices, sales, bank, payouts=()) -> dict[str, pd.DataFrame]:
    """A tiny company, so every answer can be worked out by hand."""
    day = pd.Timestamp
    return {
        "invoices": pd.DataFrame([(n, b, k, day("2026-11-01"), day(due), a, day(p) if p else pd.NaT) for n, b, k, due, a, p in invoices],
                                 columns=["invoice_id", "buyer", "billing", "issued_date", "due_date", "amount", "app_paid_date"]),
        "sales": pd.DataFrame(sales, columns=["invoice_id", "seller", "amount"]),
        "bank": pd.DataFrame([(f"B{i}", day(d), who, ref, a) for i, (ref, d, a, *payer) in enumerate(bank) for who in [payer[0] if payer else "Lab"]],
                             columns=["receipt_id", "received_date", "payer", "reference", "amount"]),
        "payouts": pd.DataFrame([(n, s, day(d), e, day(r) if r else pd.NaT) for n, s, d, e, r in payouts],
                                columns=["request_id", "seller", "requested_date", "earnings", "released_date"]),
    }


def test_pages_in_order(pages):
    assert list(pages) == ["overview", "payouts", "invoices", "explore", "agent", "about"]


def test_the_run_is_drawn_as_a_flow_and_other_demos_keep_theirs(pages):
    assert [item["kind"] for item in pages["agent"]["blocks"]] == ["stream", "thread"]
    assert [item["kind"] for item in bi.shared_pages()[1]["blocks"]] == ["runs", "thread"]


def test_a_payout_is_the_public_example():
    """DataVendor's own example: a $1,600 payout uses $2,000 of earnings."""
    rows = check_payouts(tables([("A", "Lab", "account", "2026-12-01", 2000.0, "2026-11-20")], [("A", "One", 2000.0)], [("A", "2026-11-20", 2000.0)],
                                [("P", "One", "2026-11-25", 2000.0, None)]), CLOSING)
    assert (rows[0].call, rows[0].to_bank, rows[0].fee, rows[0].days) == ("Pay", 1600.0, 400.0, 5) and FEE == 0.20


def test_a_short_transfer_is_split_in_proportion():
    rows = check_payouts(tables([("A", "Lab", "account", "2026-12-01", 1000.0, "2026-11-20")], [("A", "One", 600.0), ("A", "Two", 400.0)],
                                [("A", "2026-11-20", 500.0)], [("P", "One", "2026-11-25", 600.0, None), ("Q", "Two", "2026-11-26", 400.0, None)]), CLOSING)
    assert [(row.seller, row.call, row.backed, row.short) for row in rows] == [("One", "Pay part", 300.0, 300.0), ("Two", "Pay part", 200.0, 200.0)]


def test_money_already_paid_out_is_not_paid_twice():
    rows = check_payouts(tables([("A", "Lab", "account", "2026-12-01", 1000.0, "2026-11-10")], [("A", "One", 1000.0)], [("A", "2026-11-10", 1000.0)],
                                [("P", "One", "2026-11-11", 800.0, "2026-11-13"), ("Q", "One", "2026-11-25", 200.0, None), ("R", "One", "2026-11-26", 200.0, None)]), CLOSING)
    assert [(row.number, row.call) for row in rows] == [("Q", "Pay"), ("R", "Hold")]


def test_what_each_invoice_needs():
    rows = open_invoices(tables([
        ("late", "Lab A", "account", "2026-11-20", 100.0, None), ("soon", "Lab B", "account", "2026-12-03", 100.0, None),
        ("later", "Lab C", "account", "2026-12-20", 100.0, None), ("short", "Lab D", "account", "2026-12-01", 100.0, "2026-11-20"),
        ("done", "Lab E", "account", "2026-12-01", 100.0, "2026-11-20"), ("single", "Lab F", "purchase", "2026-11-25", 100.0, None),
    ], [("late", "One", 100.0)], [("short", "2026-11-20", 60.0), ("done", "2026-11-20", 100.0)]), CLOSING)
    assert {row.number: row.call for row in rows} == {"late": "Overdue", "short": "Not in the bank", "single": "Release", "soon": "Remind", "later": "Not due"}
    assert rows[0].number == "late" and rows[0].days_late == 10 and rows[0].sellers == {"One": 100.0}
    assert next(row for row in rows if row.number == "short").open == 40.0


def test_the_sample_shows_every_kind_of_payout(ctx):
    rows = {row.seller: row.call for row in check_payouts(ctx.source.tables, CLOSING)}
    assert rows == {"Seller Slate": "Pay", "Seller Flint": "Pay", "Seller Topaz": "Pay", "Seller Opal": "Pay part", "Seller Onyx": "Pay part", "Seller Jade": "Hold"}


def test_the_money_held_back_is_the_money_missing_from_the_bank(ctx, pages):
    """Two screens and one rule reach the same figure by different routes."""
    held = {line["label"]: line["value"] for line in lists(pages, "payouts")["summary"]}["Missing"]
    missing = {line["label"]: line["value"] for line in lists(pages, "invoices")["summary"]}["Paid in the app, not in the bank"]
    flag = next(flag for flag in ctx.result.flags if flag.rule_id == "not_in_bank")
    assert held == pytest.approx(missing) == pytest.approx(flag.actual) == 13_800


@pytest.mark.parametrize("page", ["invoices", "payouts"])
def test_the_total_is_the_sum_of_the_rows(pages, page):
    data = lists(pages, page)
    total = sum(item["value"] for item in data["items"])
    if page == "invoices":
        assert data["summary"][0]["value"] == pytest.approx(total)
    else:
        assert data["title"] == f"${total:,.0f} can go out today"


def test_the_sums_behind_each_call_add_up(pages):
    for item in lists(pages, "payouts")["items"]:
        *parts, result = [line["value"] for line in item["facts"]]
        assert sum(parts) == pytest.approx(result) == pytest.approx(item["value"]), item["name"]
    for item in lists(pages, "invoices")["items"]:
        billed, bank, *waiting, still_open = [line["value"] for line in item["facts"]]
        assert billed - bank == pytest.approx(still_open) == pytest.approx(sum(waiting)), item["name"]
    for item in lists(pages, "overview")["items"]:
        budget, other, bill, result = [line["value"] for line in item["facts"]]
        assert abs(other + bill - budget) == pytest.approx(result), item["name"]


BLANK = [("A", "Lab", "account", "2026-12-01", 100.0, "2026-11-20"), ("B", "Lab", "account", "2026-12-01", 250.0, "2026-11-20")]


@pytest.mark.parametrize("bank, found", [
    ([("A", "2026-11-20", 60.0)], [("A", "reference")]),  # the reference wins, even when the amount is short
    ([(None, "2026-11-20", 250.0)], [("B", "amount")]),
    ([(None, "2026-11-20", 250.0, "Someone else")], [(None, "")]),
    ([(None, "2026-11-20", 249.0)], [(None, "")]),
    ([("B", "2026-11-20", 250.0), (None, "2026-11-21", 250.0)], [("B", "reference"), (None, "")]),  # B is already paid
    ([("Z", "2026-11-20", 100.0)], [(None, "")]),  # a reference nobody knows
    ([(None, "2026-10-20", 100.0)], [(None, "")]),  # it came before the invoice
])
def test_how_a_bank_line_finds_its_invoice(bank, found):
    sample = tables(BLANK, [("A", "One", 100.0), ("B", "One", 250.0)], bank)
    lines = match_bank(sample, CLOSING)
    assert list(zip(lines["invoice_id"].astype(object).where(lines["invoice_id"].notna(), None), lines["how"])) == found


def test_two_invoices_for_the_same_amount_are_left_to_a_person():
    twins = [("A", "Lab", "account", "2026-12-01", 100.0, None), ("B", "Lab", "account", "2026-12-01", 100.0, None)]
    assert match_bank(tables(twins, [("A", "One", 100.0)], [(None, "2026-11-20", 100.0)]), CLOSING)["invoice_id"].isna().all()


def test_the_sql_and_the_payout_check_match_the_bank_the_same_way(ctx):
    data = ctx.source.tables
    rows = ctx.source.query(load_sql("hud", "not_in_bank"))
    for month, mine in rows.groupby("period"):
        got = match_bank(data, month).dropna(subset=["invoice_id"]).groupby("invoice_id")["amount"].sum()
        paid = data["invoices"][data["invoices"]["app_paid_date"] <= pd.Timestamp(month)]
        gap = (paid["amount"] - paid["invoice_id"].map(got).fillna(0)).clip(lower=0).groupby(paid["buyer"]).sum()
        for row in mine.itertuples():
            assert row.value == pytest.approx(gap.get(row.entity, 0.0)), (month, row.entity)


def test_every_request_is_followed_sale_by_sale(ctx, pages):
    for row in check_payouts(ctx.source.tables, CLOSING):
        assert row.sales and sum(sale.amount for sale in row.sales) == pytest.approx(row.requested), row.seller
        assert sum(sale.counts for sale in row.sales) == pytest.approx(row.backed), row.seller
    topaz = next(item for item in lists(pages, "payouts")["items"] if item["name"] == "Seller Topaz")
    assert any("by payer and amount" in step["note"] for row in topaz["trail"] for step in row["steps"])


def test_a_request_that_is_not_whole_sales_shows_no_trail():
    rows = check_payouts(tables([("A", "Lab", "account", "2026-12-01", 1000.0, "2026-11-10")], [("A", "One", 1000.0)], [("A", "2026-11-10", 1000.0)],
                                [("P", "One", "2026-11-25", 700.0, None)]), CLOSING)
    assert rows[0].call == "Pay" and rows[0].sales == ()


def test_the_figures_in_the_note_to_the_founder(pages):
    """The email quotes these, so a change to the sample may not move them."""
    table = next(item for item in pages["overview"]["blocks"] if item["kind"] == "table")
    asked, backed, short = [sum(column) for column in zip(*(row["values"] for row in table["rows"]))]
    assert short == 13_800 == asked - backed and "$13,800" in table["title"]
    assert table["rows"][0]["name"] == "Seller Jade" and lists(pages, "payouts")["title"].startswith("$90,936")
    statement = {step["label"]: step["value"] for step in next(item for item in pages["payouts"]["blocks"] if item["kind"] == "bridge")["steps"]}
    assert statement["Not in the bank"] == -13_800


def test_the_month_ties_to_the_bank_statement(ctx):
    found, bank = bank_statement(ctx.source.tables, CLOSING), ctx.source.tables["bank"]
    assert found.in_bank == bank.loc[bank["received_date"] >= "2026-11-01", "amount"].sum()
    assert (found.not_arrived, found.no_invoice, found.other_months) == (13_800, 4_250, 0) and abs(found.gap) < 0.01


def test_a_payment_seen_in_two_different_months_still_ties():
    found = bank_statement(tables([("A", "Lab", "account", "2026-12-01", 100.0, "2026-11-02"), ("B", "Lab", "account", "2026-12-01", 70.0, "2026-10-30")],
                                  [("A", "One", 100.0)], [("A", "2026-10-31", 100.0), ("B", "2026-11-02", 70.0)]), CLOSING)
    assert (found.marked_paid, found.not_arrived, found.other_months, found.in_bank, found.gap) == (100.0, 0.0, -30.0, 70.0, 0.0)


def test_the_list_to_approve_adds_up(ctx, pages):
    sheet = pd.read_csv(io.StringIO(lists(pages, "payouts")["download"]["text"]))
    assert sheet["to_send"].sum() == pytest.approx(90_936) and sheet["held_back"].sum() == 13_800
    assert sheet["approved_by"].isna().all() and len(sheet) == len(check_payouts(ctx.source.tables, CLOSING))


def test_the_bills_to_come_explain_the_two_readings(ctx, pages):
    rows = [row for row in board.build(ctx)["facts"] if row["month"] == "2026-11-30"]
    assert sum(item["value"] for item in lists(pages, "overview")["items"]) == pytest.approx(sum(row["actual"] - row["received"] for row in rows))


def test_nothing_to_do_reads_as_nothing_to_do():
    assert board.payouts([], CLOSING)["title"] == "No payout to release"
    assert board.invoices([], CLOSING)["title"] == "No invoice needs a call"


def test_an_upload_with_almost_nothing_in_it_still_gives_a_page(ctx):
    sample = {name: frame.head(5).to_csv(index=False) for name, frame in ctx.source.tables.items()}
    small = bi.context("hud", {"source": "csv", "files": sample})
    json.dumps(bi.view_model(small, board.build(small)), allow_nan=False)


def test_the_sample_downloaded_and_sent_back_gives_the_same_lists(ctx, pages):
    files = {name: frame.to_csv(index=False) for name, frame in ctx.source.tables.items()}
    back = bi.context("hud", {"source": "csv", "files": files})
    again = {page["key"]: page for page in bi.view_model(back, board.build(back))["pages"]}
    assert not back.problem and lists(again, "payouts") == lists(pages, "payouts") and lists(again, "invoices") == lists(pages, "invoices")
