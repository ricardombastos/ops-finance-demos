import re

import plotly.graph_objects as go

from engine import ui


def test_style_fig_has_illustrative_label():
    fig = ui.style_fig(go.Figure(go.Bar(x=["a"], y=[1])), "Title")
    assert any("Illustrative data" in (note.text or "") for note in fig.layout.annotations)
    assert fig.layout.paper_bgcolor == "rgba(0,0,0,0)"


def test_css_has_no_side_stripes():
    for match in re.finditer(r"border-(left|top|right|bottom)\s*:\s*(\d+)px", ui.CSS):
        assert int(match.group(2)) <= 1, match.group(0)


def test_colors_are_neutral():
    assert ui.COLORS["page"] == "#0a0a0a"
    assert ui.COLORS["tile"] == "#171717"
    assert ui.COLORS["hover"] == "#262626"
    assert ui.COLORS["text"] == "#fafafa"
    assert ui.COLORS["muted"] == "#a1a1a1"
    assert ui.COLORS["border"] == "rgba(255,255,255,.1)"
    assert ui.COLORS["line"] == "rgba(255,255,255,.08)"


def test_css_respects_reduced_motion_and_phone():
    assert "prefers-reduced-motion" in ui.CSS
    assert "max-width: 720px" in ui.CSS


def test_big_figure_html_is_static_and_escaped():
    html = ui.big_figure_html("Net loss ratio", "54.2%", "<b>plan</b> 58.0%")
    assert "54.2%" in html and "&lt;b&gt;" in html and "<script" not in html


def test_palette_is_one_calm_blue_and_one_brick_with_no_green_or_amber():
    assert ui.COLORS["accent"] == "#8db6de" and ui.COLORS["brick"] == "#e5938c"
    assert "green" not in ui.COLORS and "medium" not in ui.COLORS
    for banned in ("#22c55e", "#f59e0b", "#3b82f6", "#ef4444"):
        assert banned not in ui.CSS


def test_css_loads_no_default_look():
    assert "Geist" in ui.CSS and "Instrument Sans" in ui.CSS
    assert "tabular-nums" in ui.CSS
    assert "text-transform: uppercase" not in ui.CSS and "text-transform:uppercase" not in ui.CSS


def test_headline_says_the_answer_in_words():
    from tests.helpers import forecast_flag, now_flag

    assert ui.headline([]) == "Nothing is past a limit, and nothing is on pace to be."
    assert ui.headline([now_flag()]) == "One limit is breached."
    assert ui.headline([forecast_flag()]) == "No limit is breached. One will be at this rate."
    many = [now_flag(), forecast_flag(), forecast_flag(), forecast_flag()]
    assert ui.headline(many) == "One limit is breached. Three more will be at this rate."
    assert ui.headline([now_flag(), now_flag()]) == "Two limits are breached."


def test_sparkline_draws_history_limit_and_projection():
    from tests.helpers import forecast_flag, now_flag

    ahead = ui.sparkline_svg(forecast_flag())
    assert ahead.startswith("<svg") and ahead.count("<polyline") == 1
    assert "stroke-dasharray" in ahead  # the limit, and the dotted path to it
    assert ahead.count("<line") == 2
    now = ui.sparkline_svg(now_flag())
    assert now.count("<line") == 1 and "<script" not in now


def test_flag_rows_escape_names_and_say_state_in_words():
    from engine.explain import explain
    from tests.helpers import forecast_flag, now_flag

    flags = [now_flag(entity="<img src=x>"), forecast_flag()]
    html = ui.flag_rows_html(flags, {flag.id: explain(flag) for flag in flags})
    assert "<img" not in html and "&lt;img" in html
    assert "Past limit" in html and "At this rate" in html
    assert "Illustrative data" in html
    assert ui.flag_rows_html([], {}) .count("fd-row") == 0


def test_figures_share_one_size_and_escape():
    html = ui.figures_html([("Net loss ratio", "57.2%", "Plan 58.0%"), ("<b>x</b>", "1.78x", "", "modeled")])
    assert html.count("fd-fig-value") == 2 and "&lt;b&gt;" in html and "ink-modeled" in html


def test_table_right_aligns_numbers_and_marks_calculated_columns():
    import pandas as pd

    frame = pd.DataFrame({"Reported": ["$1.0M", "<i>"], "Projected": ["$1.2M", ""]}, index=["2026 Q1", "2026 Q2"])
    html = ui.table_html(frame, modeled=["Projected"])
    assert html.count("<tr") == 3 and "&lt;i&gt;" in html and "<i>" not in html
    assert 'class="ink-modeled"' in html and "fd-table-wrap" in html
