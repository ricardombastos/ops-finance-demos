import re

import pytest

from apps.corgi.newline import PRESETS, LineParams, draft_memo, evaluate_line
from engine.rules import fmt


def params(**overrides) -> LineParams:
    base = dict(
        name="Test line", carrier="Admitted carrier", market_premium_usd=120_000_000, target_share=0.10,
        months_to_target=1, rate_index=1.0, expected_loss_ratio=0.60, expense_ratio=0.25, ceded_share=0.0,
        launch_cost_usd=0.0, max_premium_to_capital=2.0, months=36,
    )
    base.update(overrides)
    return LineParams(**base)


def test_steady_state_written_premium():
    monthly = evaluate_line(params()).monthly
    assert monthly["written"].iloc[-1] == pytest.approx(1_000_000, rel=0.01)


def test_combined_ratio_is_loss_ratio_plus_expense_ratio():
    # Both parts on the same base, so the memo's own figures add up.
    assert evaluate_line(params()).combined_ratio == pytest.approx(0.60 + 0.25)
    assert evaluate_line(params(rate_index=1.1, ceded_share=0.3)).combined_ratio == pytest.approx(0.60 / 1.1 + 0.25)
    monthly = evaluate_line(params()).monthly
    assert monthly["losses"].sum() == pytest.approx(0.60 * monthly["net_earned"].sum())


def test_presets_verdict_matches_their_per_policy_economics():
    from apps.corgi.newline import verdict

    for preset in PRESETS:
        per_policy = preset.expected_loss_ratio / preset.rate_index + preset.expense_ratio
        assert (verdict(evaluate_line(preset)) == "Do not launch") == (per_policy >= 1)


def test_rate_index_lowers_loss_ratio():
    base, priced_up = evaluate_line(params()), evaluate_line(params(rate_index=1.1))
    ratio = lambda r: r.monthly["losses"].sum() / r.monthly["net_earned"].sum()
    assert ratio(priced_up) == pytest.approx(0.60 / 1.1)
    assert ratio(priced_up) < ratio(base)


def test_ceded_share_reduces_net():
    result = evaluate_line(params(ceded_share=0.3))
    assert result.monthly["net_earned"].sum() == pytest.approx(0.7 * result.monthly["earned"].sum())


def test_payback_none_when_unprofitable():
    assert evaluate_line(params(expected_loss_ratio=0.95, launch_cost_usd=1_000_000)).payback_month is None


def test_payback_found_when_profitable():
    result = evaluate_line(params(launch_cost_usd=500_000))
    assert result.payback_month is not None
    assert result.monthly["cumulative_result"].iloc[result.payback_month - 1] >= 0


def test_capital_tracks_premium():
    result = evaluate_line(params())
    assert result.peak_capital_usd == pytest.approx(result.monthly["capital_needed"].max())
    # 12 months at 1M a month over a 2.0 limit.
    assert result.monthly["capital_needed"].iloc[-1] == pytest.approx(6_000_000, rel=0.02)


def test_presets_are_valid():
    assert PRESETS[0].name == "Restaurants on the admitted carrier in one new state"
    for preset in PRESETS:
        assert evaluate_line(preset).monthly.shape[0] == preset.months


def test_memo_numbers_from_result():
    preset = PRESETS[0]
    result = evaluate_line(preset)
    memo = draft_memo(preset, result)
    allowed = {
        fmt(result.combined_ratio, "pct"), fmt(result.peak_capital_usd, "usd"), fmt(result.year3_written, "usd"),
        fmt(result.total_result, "usd"), fmt(preset.expected_loss_ratio, "pct"), fmt(preset.expense_ratio, "pct"),
        fmt(preset.ceded_share, "pct"), fmt(preset.market_premium_usd, "usd"), fmt(preset.target_share, "pct"),
        fmt(preset.launch_cost_usd, "usd"), fmt(preset.max_premium_to_capital, "ratio"),
    }
    for token in re.findall(r"-?\$[\d.,]+[KMB]?|[\d.]+%|[\d.]+x", memo):
        assert token.rstrip(".,") in allowed, token
    assert len(memo.split()) < 250


def test_memo_sections_and_no_em_dash():
    preset = PRESETS[0]
    memo = draft_memo(preset, evaluate_line(preset))
    for heading in ("Recommendation", "Economics", "Capital", "Risks", "Next step"):
        assert f"## {heading}" in memo
    assert "\u2014" not in memo


def test_first_preset_opens_on_a_launch():
    from apps.corgi.newline import verdict

    assert verdict(evaluate_line(PRESETS[0])) == "Launch"
    assert {verdict(evaluate_line(preset)) for preset in PRESETS} >= {"Launch", "Do not launch"}


def test_memo_recommends_against_unprofitable_line():
    bad = params(expected_loss_ratio=0.95, launch_cost_usd=1_000_000)
    assert "Do not launch" in draft_memo(bad, evaluate_line(bad))


def test_the_answer_is_one_row_with_a_solid_mark():
    from engine import ui
    html = ui.answer_html("Launch", "go", [("Combined ratio", "82.0%", "Profit under 100%"), ("Payback", "Month 25", "")])
    assert html.count("fd-answer-cell") == 3
    assert "fd-mark-go" in html and "Launch" in html and ui.ICONS["check"] not in html


def test_every_verdict_has_its_own_mark():
    from apps.corgi.pages import VERDICT_TONE
    from engine import ui
    assert set(VERDICT_TONE) == {"Launch", "Hold", "Do not launch"}
    assert len({ui.MARKS[tone] for tone in VERDICT_TONE.values()}) == 3
