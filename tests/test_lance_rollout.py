import re

import pytest

from apps.lance.rollout import PRESETS, Group, draft_memo, plan, verdict


def group(**overrides) -> Group:
    base = dict(name="Test group", hotels=12, monthly_price=3_300.0, promised_weeks=6, pairs=1, waiting=4, vendor_share=0.24)
    base.update(overrides)
    return Group(**base)


def test_hotels_already_waiting_go_first():
    # One pair installs 8 a month, so 11 hotels in 6 weeks. 4 were already waiting, which leaves 7 of the 12.
    assert plan(group()).on_time == 7
    assert plan(group(waiting=0)).on_time == 11
    assert plan(group(waiting=50)).on_time == 0


def test_weeks_to_finish_uses_the_same_pace():
    result = plan(group())
    assert result.weeks == pytest.approx((4 + 12) / (8 * 12 / 52))
    assert plan(group(pairs=2)).weeks == pytest.approx(result.weeks / 2)


def test_verdicts():
    assert verdict(plan(group(pairs=2))) == "Commit"
    assert verdict(plan(group())) == "Phase it"
    assert verdict(plan(group(hotels=40, promised_weeks=8))) == "Move the date"


def test_commit_exactly_when_the_last_hotel_makes_the_date():
    for hotels in range(2, 41, 3):
        for weeks in range(2, 25):
            for pairs in range(1, 5):
                result = plan(group(hotels=hotels, promised_weeks=weeks, pairs=pairs))
                assert (verdict(result) == "Commit") == (result.weeks <= weeks), (hotels, weeks, pairs)


def test_pairs_needed_is_the_fewest_that_make_the_date():
    result = plan(group())
    assert result.pairs_needed == 2
    assert plan(group(pairs=result.pairs_needed)).weeks <= 6 < plan(group(pairs=result.pairs_needed - 1)).weeks


def test_money():
    result = plan(group())
    assert result.monthly_revenue == pytest.approx(12 * 3_300)
    assert result.install_cost == pytest.approx(12 * 3_000)
    assert result.months_to_earn_back == pytest.approx(3_000 / (3_300 * 0.76))


def test_the_three_examples_show_the_three_answers():
    from dataclasses import replace
    calls = [verdict(plan(replace(preset, waiting=4))) for preset in PRESETS]
    assert calls == ["Phase it", "Commit", "Move the date"]


@pytest.mark.parametrize("overrides", [{}, {"pairs": 2}, {"hotels": 40, "promised_weeks": 8}, {"waiting": 0, "hotels": 1}])
def test_memo_agrees_with_the_plan(overrides):
    chosen = group(**overrides)
    result = plan(chosen)
    memo = draft_memo(chosen, result)
    assert f"**{verdict(result)}.**" in memo
    assert f"{result.on_time} of {chosen.hotels}" in memo
    assert "\u2014" not in memo and not re.search(r"\b1 (hotels|pairs|weeks)\b", memo)


def test_the_memo_reads_like_a_person_wrote_it_at_the_edges():
    from dataclasses import replace
    from apps.lance.rollout import PRESETS, draft_memo, plan

    def memo(**changes):
        group = replace(PRESETS[0], waiting=4, vendor_share=0.24, **changes)
        return draft_memo(group, plan(group))

    assert "None of the 11 hotels would be live by week 2. They need until week 9." in memo(hotels=11, promised_weeks=2, pairs=1)
    assert "The hotel would not be live by week 2. It needs until week 3." in memo(hotels=1, promised_weeks=2, pairs=1)
    assert "The hotel can be live by week 2" in memo(hotels=1, promised_weeks=2, pairs=2)
