"""The math behind Next dollar, Diagnose and A/B check, against hand-worked or simulated answers."""
import math

import numpy as np
import pytest

from apps.pika.growth import TESTS, Channel, diagnose, move_budget, move_verdict
from engine.abtest import Test as Trial, read_test, visitors_needed

WEAK = Channel("Weak", 10_000, 2_000, 60_000, 100, 2_000)
STRONG = Channel("Strong", 10_000, 5_000, 150_000, 250, 5_000)


def test_with_no_fade_each_moved_dollar_earns_the_average_return():
    move = move_budget(WEAK, STRONG, 1_000, 1.0)
    assert move.revenue == pytest.approx(1_000 * 0.5 - 1_000 * 0.2)
    assert move.payers == pytest.approx(25 - 10)


def test_fade_makes_a_move_worth_less():
    gains = [move_budget(WEAK, STRONG, 5_000, fade).revenue for fade in (1.0, 0.7, 0.5)]
    assert gains == sorted(gains, reverse=True)


def test_moving_between_equal_channels_never_helps():
    move = move_budget(STRONG, STRONG, 3_000, 0.7)
    assert move.revenue < 0 and move_verdict(move) == "Leave it"


def test_verdict_needs_the_whole_range_above_zero():
    assert move_verdict(move_budget(WEAK, STRONG, 2_000, 0.7)) == "Move it"
    close = Channel("Close", 10_000, 2_300, 69_000, 115, 2_300)
    assert move_verdict(move_budget(WEAK, close, 1_000, 0.95)) == "Test it first"


def test_the_return_range_covers_the_truth_about_95_times_in_100():
    rng = np.random.default_rng(3)
    prices, shares, expected, spend = np.array([10.0, 35.0, 95.0]), [0.74, 0.21, 0.05], 250, 16_000.0
    truth = expected * float(prices @ shares) / spend
    hits = 0
    for _ in range(2_000):
        paid = rng.choice(prices, size=rng.poisson(expected), p=shares)
        low, high = Channel("x", spend, paid.sum(), (paid**2).sum(), len(paid), paid.sum()).range_95()
        hits += low <= truth <= high
    assert 0.93 <= hits / 2_000 <= 0.97


def test_effects_add_up_to_the_change_and_name_the_step_that_moved():
    before = {"view_price": 6.0, "click_rate": 15.0, "signup_rate": 0.22, "paid_rate": 0.035}
    result = diagnose(before, {**before, "click_rate": 10.0, "signup_rate": 0.21})
    assert result.before == pytest.approx(6.0 / (15.0 * 0.22 * 0.035))
    assert sum(result.effects.values()) == pytest.approx(result.change)
    assert result.cause == "click_rate"
    better = diagnose(before, {**before, "paid_rate": 0.05})
    assert better.change < 0 and better.cause == "paid_rate"


def test_no_change_blames_nobody():
    steps = {"view_price": 6.0, "click_rate": 15.0, "signup_rate": 0.22, "paid_rate": 0.035}
    assert diagnose(steps, steps).cause is None
    assert diagnose(steps, {**steps, "click_rate": 14.8}).cause is None


def test_the_three_examples_give_three_different_answers():
    assert [read_test(test, 0.10).verdict for test in TESTS] == ["Ship B", "Keep running", "Fix the split"]


def test_the_early_lead_and_the_uneven_split_would_fool_a_simple_test():
    """Both pass the usual 5% test, which is why the other two checks come first."""
    for test in TESTS[1:]:
        assert read_test(test, 0.10).chance < 0.05


def test_a_b_figures_match_hand_worked_ones():
    reading = read_test(Trial("t", 10_000, 10_000, 0.10, 0.11), 0.10)
    # pooled 0.105, standard error sqrt(0.105 * 0.895 * 2 / 10000) = 0.0043354, z = 2.3066
    assert reading.chance == pytest.approx(math.erfc(2.3066 / math.sqrt(2)), abs=1e-4)
    assert reading.split_chance == pytest.approx(1.0)
    assert (reading.low + reading.high) / 2 == pytest.approx(0.01)


def test_sample_size_matches_the_textbook_figure_and_gives_80_percent_power():
    needed = visitors_needed(0.10, 0.10)
    assert needed == pytest.approx(14_750, abs=10)
    rng = np.random.default_rng(5)
    a, b = rng.binomial(needed, 0.10, 4_000) / needed, rng.binomial(needed, 0.11, 4_000) / needed
    pooled = (a + b) / 2
    caught = np.abs(b - a) / np.sqrt(pooled * (1 - pooled) * 2 / needed) > 1.96
    assert 0.78 <= caught.mean() <= 0.82


def test_worse_and_level_results_are_called_as_such():
    assert read_test(Trial("t", 20_000, 20_000, 0.12, 0.10), 0.10).verdict == "Keep A"
    assert read_test(Trial("t", 20_000, 20_000, 0.12, 0.121), 0.10).verdict == "No winner"
