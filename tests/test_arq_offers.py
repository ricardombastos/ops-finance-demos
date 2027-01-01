"""The sums behind the next offer and the points bill, checked by hand and against the SQL."""
import pandas as pd
import pytest

from apps.arq.offers import check_bill, next_offer, spent_first
from engine.registry import sample_source
from engine.sources import load_sql

LIMIT = 84


def test_two_steps_pay_the_same_points_for_a_third_of_the_cost():
    """10,000 points at R$29 per 1,000 and R$5.70 a dollar are $50.88, and $100 brings a fee of $0.50."""
    at_once, in_steps = next_offer(10_000, 0, 0.24, 29, LIMIT), next_offer(3_500, 1, 0.24, 29, LIMIT)
    assert at_once.cost == pytest.approx((10 * 29 / 5.70 - 0.50) / 0.24)
    assert in_steps.cost == pytest.approx((3.5 * 29 / 5.70 - 0.50) / 0.24 + 6_500 * (29 / 5_700 - 0.005))
    assert (round(at_once.cost), round(in_steps.cost)) == (210, 73)


def test_the_range_is_three_points_more_or_fewer_people():
    found = next_offer(5_500, 0, 0.35, 29, LIMIT)
    assert found.low == pytest.approx(next_offer(5_500, 0, 0.38, 29, LIMIT).cost)
    assert found.high == pytest.approx(next_offer(5_500, 0, 0.32, 29, LIMIT).cost)
    assert found.low < found.cost < found.high


@pytest.mark.parametrize("first, per_usd, brl", [(3_500, 1, 29), (10_000, 0, 29), (5_500, 2, 25)])
def test_the_share_that_must_stay_is_where_the_cost_meets_the_limit(first, per_usd, brl):
    least = next_offer(first, per_usd, 0.24, brl, LIMIT).least
    assert next_offer(first, per_usd, least, brl, LIMIT).cost == pytest.approx(LIMIT)


def test_a_second_step_dearer_than_the_limit_has_no_share_that_works():
    assert next_offer(1_000, 3, 0.5, 37, 10).least is None


def test_a_second_step_is_never_counted_as_a_gain():
    """Half a point per dollar costs less than the fee. That extra is left out, so it cannot make the first step look cheap."""
    assert next_offer(3_500, 0.5, 0.24, 29, LIMIT).cost == pytest.approx(next_offer(3_500, 0, 0.24, 29, LIMIT).cost)


def test_months_to_earn_it_back():
    assert next_offer(3_500, 1, 0.24, 29, LIMIT).months == pytest.approx(next_offer(3_500, 1, 0.24, 29, LIMIT).cost / 7)


def _small() -> dict[str, pd.DataFrame]:
    """Six people and every way a line can be wrong."""
    day = pd.Timestamp("2027-01-10")
    people = [(1, "Big", 100.0, 0.0, 0.0, 100.0), (2, "Big", 100.0, 100.0, 0.0, 0.0), (3, "Per dollar", 400.0, 0.0, 0.0, 400.0),
              (4, "Big", 100.0, 0.0, 30.0, 70.0), (5, "Big", 250.0, 0.0, 40.0, 210.0), (6, "Per dollar", 900.0, 0.0, 0.0, 900.0)]
    customers = pd.DataFrame([(number, offer, day, day, converted, 0.5, None, back, spent, held) for number, offer, converted, back, spent, held in people],
                             columns=["customer_id", "offer", "joined_date", "check_date", "converted_usd", "fee_usd", "changed_back_date", "changed_back_usd", "card_spend_usd", "held_usd"])
    lines = [("a", 1, "Big", 1000), ("b", 2, "Big", 1000), ("c", 3, "Per dollar", 400), ("d", 3, "Big", 1000), ("e", 1, "Big", 1000),
             ("f", 9, "Big", 1000), ("g", 5, "Big", 1000), ("h", 6, "Per dollar", 900)]
    return {"customers": customers,
            "offers": pd.DataFrame([("Big", 1000, 0, 1000, 5.0), ("Per dollar", 0, 1, 500, 5.0)], columns=["offer", "points", "points_per_usd", "most_points", "usd_per_1000_points"]),
            "bill": pd.DataFrame([(line, number, offer, points, day, points * 0.005) for line, number, offer, points in lines],
                                 columns=["line_id", "customer_id", "offer", "points", "credited_date", "amount_usd"]),
            "activity": pd.DataFrame([(pd.Timestamp("2027-03-31"), 4)], columns=["month", "customer_id"])}


def test_every_line_gets_one_reason():
    found = check_bill(_small()).set_index("line_id")
    assert found["reason"].to_dict() == {"a": "Owed", "b": "Changed back", "c": "Owed", "d": "Second offer", "e": "Does not match",
                                         "f": "Does not match", "g": "Owed", "h": "Does not match"}
    assert found["due_usd"].to_dict() == {"a": 5.0, "b": 0, "c": 2.0, "d": 0, "e": 0, "f": 0, "g": 5.0, "h": 2.5}  # h: billed 900 points, the most is 500


def test_who_spent_on_the_card_before_the_check():
    found = spent_first(_small())
    assert found["customer_id"].tolist() == [4] and found["points_usd"].tolist() == [5.0]


def test_the_bill_ties_to_the_sql():
    source = sample_source("arq")
    lines = check_bill(source.tables)
    frame = source.query(load_sql("arq", "offer_month"))
    last = frame[frame["period"] == frame["period"].max()].set_index("entity")
    mine = lines.groupby("offer")[["amount_usd", "due_usd"]].sum()
    for offer, row in last.iterrows():
        assert row["billed_usd"] == pytest.approx(mine.loc[offer, "amount_usd"])
        assert row["not_owed_usd"] == pytest.approx(mine.loc[offer, "amount_usd"] - mine.loc[offer, "due_usd"])


def test_the_facts_and_the_rules_read_the_same_cost():
    source = sample_source("arq")
    facts = source.query(load_sql("arq", "offer_month")).set_index(["period", "entity"])
    rule = source.query(load_sql("arq", "cost_per_kept")).set_index(["period", "entity"])["value"]
    assert (facts["net_cost_usd"] / facts["active"] - rule).abs().max() < 1e-9
