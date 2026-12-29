from datetime import date

import pandas as pd
import pytest

from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source
from engine.sources import SampleDuckDB, load_sql
from apps.hud.billing import match_bank
from apps.hud.seed import build_tables

AS_OF = date(2026, 12, 1)
CLOSING = pd.Timestamp("2026-11-30")


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("hud", explain_mode="template").flags}


@pytest.fixture(scope="module")
def source():
    return sample_source("hud")


def latest(source, metric: str) -> pd.DataFrame:
    rows = source.query(load_sql("hud", metric))
    return rows[rows["period"] == rows["period"].max()].set_index("entity")


def test_only_the_seeded_stories(flags):
    assert sorted(flags) == ["budget_used:Compute:now", "days_late:Lab Birch:now", "not_in_bank:Lab Cedar:now",
                             "on_account:Lab Maple:forecast", "payout_wait:Seller Slate:now"]


@pytest.mark.parametrize("seed", [7, 8, 9])
def test_clean_data_no_flags(seed):
    calm = SampleDuckDB(build_tables(seed=seed, stories=False))
    assert run_cycle("hud", source=calm, explain_mode="template").flags == []


def test_the_warning_lands_far_enough_ahead_to_act_on(flags):
    assert 14 <= (flags["on_account:Lab Maple:forecast"].date_expected - AS_OF).days <= 90


def test_tables_match_config_schema(source):
    for table, columns in load_app("hud").tables.items():
        assert set(columns) == set(source.tables[table].columns), table


def test_seed_is_deterministic(source):
    assert source.tables["sales"].equals(sample_source("hud").tables["sales"])


def test_every_invoice_is_the_sum_of_its_sales(source):
    sales = source.tables["sales"].groupby("invoice_id")["amount"].sum()
    billed = source.tables["invoices"].set_index("invoice_id")["amount"]
    assert (sales.sort_index() - billed.sort_index()).abs().max() < 0.01


def test_the_bank_never_shows_more_than_was_billed(source):
    billed = source.tables["invoices"].set_index("invoice_id")["amount"]
    received = match_bank(source.tables, CLOSING).groupby("invoice_id")["amount"].sum()
    assert (received <= billed.reindex(received.index) + 0.01).all()


def test_compute_is_only_over_once_the_late_bill_counts(source):
    rows = latest(source, "budget_used")
    received = rows["received"] / rows["budget"]
    assert received["Compute"] < 0.9 and received.idxmax() == "Contractors"
    assert rows["value"]["Compute"] > 1.2 and rows["value"].idxmax() == "Compute"


def test_budget_used_matches_a_separate_calculation(source):
    actual = source.tables["bills"].groupby(["month", "line"])["amount"].sum()
    budget = source.tables["budget"].set_index(["month", "line"])["budget"]
    found = source.query(load_sql("hud", "budget_used"))
    found["period"] = pd.to_datetime(found["period"])
    found = found.set_index(["period", "entity"])["value"].sort_index()
    assert found.to_numpy() == pytest.approx((actual / budget).sort_index().to_numpy())


def test_on_account_matches_a_separate_calculation(source):
    sales = source.tables["sales"].merge(source.tables["invoices"][["invoice_id", "app_paid_date"]], on="invoice_id", how="left")
    owed = sales[(sales["billing"] == "account") & ~(sales["app_paid_date"] <= CLOSING)].groupby("buyer")["amount"].sum()
    rows = latest(source, "on_account")["value"]
    for buyer, value in rows.items():
        assert value == pytest.approx(owed.get(buyer, 0.0)), buyer


def test_a_buyer_with_a_late_statement_buys_nothing_more(source):
    sales = source.tables["sales"]
    assert sales[(sales["buyer"] == "Lab Birch") & (sales["sold_date"] > "2026-10-31")].empty


def test_seeded_flags_all_have_a_cached_explanation():
    assert {item.source for item in run_cycle("hud").explanations.values()} == {"claude-cached"}


def test_the_forecast_date_in_the_note_is_the_real_one(flags):
    when = flags["on_account:Lab Maple:forecast"].date_expected
    assert f"{when:%b} {when.day}" in run_cycle("hud").explanations["on_account:Lab Maple:forecast"].text
