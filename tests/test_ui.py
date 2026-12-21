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


def test_css_respects_reduced_motion_and_phone():
    assert "prefers-reduced-motion" in ui.CSS
    assert "max-width: 640px" in ui.CSS


def test_big_figure_html_is_static_and_escaped():
    html = ui.big_figure_html("Net loss ratio", "54.2%", "<b>plan</b> 58.0%")
    assert "54.2%" in html and "&lt;b&gt;" in html and "<script" not in html


def test_flag_chart_marks_limit_and_projection():
    from engine.explain import explain
    from tests.helpers import forecast_flag

    fig = ui.flag_chart(forecast_flag())
    names = [trace.name for trace in fig.data]
    assert names == ["Actual", "At this rate"]
    assert any("Illustrative data" in (note.text or "") for note in fig.layout.annotations)
    assert len(fig.layout.shapes) == 1  # the limit line
