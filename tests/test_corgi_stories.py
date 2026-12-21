from datetime import date

import pytest

from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source

pytestmark = pytest.mark.corgi


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("corgi", explain_mode="template").flags}


def test_cyber_forecast_window(flags):
    flag = flags["loss_ratio_limit:Cyber:forecast"]
    assert date(2027, 2, 8) <= flag.date_expected <= date(2027, 3, 8)
    assert flag.actual < 0.65
    assert "loss_ratio_limit:Cyber:now" not in flags


def test_trucking_central_now(flags):
    flag = flags["trucking_frequency:Central:now"]
    assert flag.actual > 22.0 and flag.severity == "high"


def test_broker_share_forecast(flags):
    flag = flags["broker_share:Small business:forecast"]
    assert flag.actual < 0.50 and (flag.date_expected - date(2026, 12, 14)).days <= 120


def test_admitted_capital_forecast(flags):
    flag = flags["premium_to_capital:Admitted carrier:forecast"]
    assert flag.actual < 2.5 and (flag.date_expected - date(2026, 12, 14)).days <= 180


def test_only_the_four_seeded_stories(flags):
    assert sorted(flags) == [
        "broker_share:Small business:forecast",
        "loss_ratio_limit:Cyber:forecast",
        "premium_to_capital:Admitted carrier:forecast",
        "trucking_frequency:Central:now",
    ]


def test_clean_data_no_flags():
    assert run_cycle("corgi", source=sample_source("corgi", stories=False), explain_mode="template").flags == []


def test_stage_premiums_in_band():
    source = sample_source("corgi")
    frame = source.query(
        "SELECT stage, SUM(written_premium) / SUM(CASE WHEN line = 'D&O' THEN policies_bound ELSE 0 END) AS package "
        "FROM policies WHERE vertical = 'Startups' GROUP BY stage"
    ).set_index("stage")["package"]
    assert 2_000 <= frame["Seed"] <= 4_000
    assert 10_000 <= frame["Series A"] <= 25_000
    assert 30_000 <= frame["Growth"] <= 100_000


def test_tables_match_config_schema():
    source = sample_source("corgi")
    for table, columns in load_app("corgi").tables.items():
        assert set(columns) <= set(source.tables[table].columns), table


def test_seed_is_deterministic():
    a, b = sample_source("corgi"), sample_source("corgi")
    assert a.tables["claims"]["incurred"].sum() == b.tables["claims"]["incurred"].sum()


def test_small_business_starts_august_2026():
    source = sample_source("corgi")
    first = source.query("SELECT MIN(month) AS m FROM policies WHERE vertical = 'Small business'")["m"].iloc[0]
    assert str(first)[:7] == "2026-08"


def test_seeded_flags_all_have_a_cached_explanation():
    from engine.cycle import run_cycle

    result = run_cycle("corgi")
    assert {exp.source for exp in result.explanations.values()} == {"claude-cached"}


def test_claims_triangle_is_believable():
    """Each accident quarter of a mature line should land near its priced loss ratio, not far above it."""
    from apps.corgi.pages import chain_ladder
    from engine.sources import load_sql

    source = sample_source("corgi")
    cells = source.query(load_sql("corgi", "claims_triangle"))
    earned = source.query(load_sql("corgi", "earned_by_line_quarter"))
    for line in ("Cyber", "D&O", "Trucking auto liability"):
        subset = cells[(cells["line"] == line) & (cells["calendar_quarter"] <= "2026-07-01")]
        table = subset.pivot_table(index="accident_quarter", columns="dev_quarter", values="incurred", aggfunc="sum")
        table = table.sort_index().sort_index(axis=1).fillna(0).cumsum(axis=1)
        for position, quarter in enumerate(table.index):
            known = len(table.index) - position
            table.loc[quarter, [c for c in table.columns if c >= known]] = float("nan")
        ultimate = chain_ladder(table)
        premium = earned[earned["line"] == line].set_index("accident_quarter")["earned_premium"]
        ratios = (ultimate / premium.reindex(ultimate.index)).dropna()
        assert len(ratios) == 7, line
        assert ratios.between(0.35, 0.95).all(), (line, ratios.round(2).to_dict())
