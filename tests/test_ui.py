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
    dark = ui.PALETTES["dark"]
    assert (dark["page"], dark["tile"], dark["hover"]) == ("#0a0a0a", "#171717", "#262626")
    assert (dark["text"], dark["muted"]) == ("#fafafa", "#a1a1a1")
    assert ui.COLORS["page"] == "#ffffff"  # light is the default


def test_css_respects_reduced_motion_and_phone():
    assert "prefers-reduced-motion" in ui.CSS
    assert "max-width: 720px" in ui.CSS


def test_big_figure_html_is_static_and_escaped():
    html = ui.big_figure_html("Net loss ratio", "54.2%", "<b>plan</b> 58.0%")
    assert "54.2%" in html and "&lt;b&gt;" in html and "<script" not in html


def test_palette_is_one_calm_blue_and_one_brick_with_no_green_or_amber():
    assert ui.PALETTES["dark"]["accent"] == "#8db6de" and ui.PALETTES["dark"]["brick"] == "#e5938c"
    assert "green" not in ui.COLORS and "medium" not in ui.COLORS
    for banned in ("#22c55e", "#f59e0b", "#3b82f6", "#ef4444"):
        assert banned not in ui.CSS


def test_css_loads_no_default_look():
    assert "Geist" in ui.CSS and "Instrument Sans" in ui.variables_css("dark")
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


def test_light_and_dark_palettes_have_the_same_names_and_css_uses_only_variables():
    assert set(ui.PALETTES["light"]) == set(ui.PALETTES["dark"])
    assert not re.search(r"#[0-9a-fA-F]{6}", ui.CSS)
    for name in re.findall(r"var\(--fd-([a-z-]+)\)", ui.CSS):
        assert f"--fd-{name}:" in ui.variables_css("dark"), name
    assert "--fd-page: #ffffff;" in ui.variables_css("light")
    assert "--fd-page: #0a0a0a;" in ui.variables_css("dark")


def test_text_contrast_is_at_least_4_5_in_both_modes():
    def luminance(color):
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    for kind, palette in ui.PALETTES.items():
        for ink in ("text", "soft", "muted", "accent", "brick"):
            for surface in ("page", "tile"):
                a, b = sorted([luminance(palette[ink]), luminance(palette[surface])], reverse=True)
                assert (a + 0.05) / (b + 0.05) >= 4.5, (kind, ink, surface)


def test_tracked_table_lists_every_series_with_status_words():
    from engine import monitor
    from engine.config import load_app
    from engine.registry import sample_source
    from engine.rules import load_rules

    tracked = monitor.tracked_series(load_rules("corgi"), sample_source("corgi"), "corgi", load_app("corgi").as_of)
    html = ui.tracked_table_html(tracked)
    assert html.count("<tr>") == len(tracked) + 1
    assert "Past limit" in html and "At this rate" in html and "Within limit" in html
    assert "% over" in html and "% left" in html


def test_tiles_and_log_escape_text():
    assert "&lt;b&gt;" in ui.tiles_html([("<b>", "19", "x", "now")])
    assert "&lt;i&gt;" in ui.log_html([("Load", "<i>")])


def test_a_demo_can_carry_its_company_brand_and_it_stays_readable():
    from engine.config import load_app

    brand = load_app("corgi").brand
    try:
        ui.set_brand(brand)
        light, dark = ui.palette("light"), ui.palette("dark")
        assert light["accent"] == "#ff5c00" and light["page"] == "#fffaf7"
        assert set(light) == set(ui.PALETTES["light"])
        css = ui.variables_css("light")
        assert "--fd-button: #ff5c00;" in css

        def luminance(color):
            channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

        for kind, colors in (("light", light), ("dark", dark)):
            for ink in ("text", "soft", "muted", "accent-ink", "brick"):
                for surface in ("page", "tile"):
                    a, b = sorted([luminance(colors[ink]), luminance(colors[surface])], reverse=True)
                    assert (a + 0.05) / (b + 0.05) >= 4.5, (kind, ink, surface)
    finally:
        ui.set_brand(None)
    assert ui.palette("light")["page"] == "#ffffff"
    assert "--fd-radius: 8px;" in ui.variables_css("dark")
    assert "--fd-page: #0a0a0a;" in ui.variables_css("dark")


def test_light_is_the_default_and_dark_is_a_switch():
    assert ui.mode() == "light"
    css = ui.variables_css()
    assert "--fd-page: #ffffff;" in css and "#0a0a0a;" not in css.split("--fd-text")[0]
    assert "prefers-color-scheme" not in css


def test_icons_are_one_set():
    for name in ("alert", "trend", "check", "database", "search", "flag", "pen", "message", "pause"):
        svg = ui.icon_html(name)
        assert 'viewBox="0 0 24 24"' in svg and 'stroke-width="1.5"' in svg and 'width="16"' in svg
    assert "alert" in ui.STATUS_ICONS.values()
    assert ui.status_html("now").count("<svg") == 1 and "Past limit" in ui.status_html("now")


def test_slider_fill_follows_the_value():
    css = ui.slider_css("nl-m-0", 0.25)
    assert ".st-key-nl-m-0" in css and "--fd-pct: 25.0%" in css
    assert ui.slider_css("k", 2.0).count("100.0%") == 1


def test_flag_panel_uses_the_page_palette_not_black():
    html = ui.panel_html("<p>x</p>")
    assert 'class="fd-panel"' in html and "style=" not in html and "<p>x</p>" in html


def test_motion_is_quick_and_never_tied_to_scroll_position():
    assert "animation-timeline" not in ui.CSS and "420ms" not in ui.CSS
    assert "prefers-reduced-motion" in ui.CSS


def test_a_limit_is_a_shaded_zone_with_a_solid_edge_and_its_name():
    import plotly.graph_objects as go
    fig = ui.limit_line(go.Figure(), 0.5, "Limit 50.0%")
    zone, edge = fig.layout.shapes
    assert zone.type == "rect" and zone.y0 == 0.5 and zone.y1 > 0.5 and zone.fillcolor.startswith("rgba(")
    assert edge.type == "line" and edge.line.dash in (None, "solid")
    assert fig.layout.annotations[0].text == "Limit 50.0%"
    floor = ui.limit_line(go.Figure(), 0.18, "Floor 18.0%", breach="below")
    assert floor.layout.shapes[0].y1 < 0.18
    assert ui.tint("#b42318", 0.08) == "rgba(180,35,24,0.08)"


def test_charts_sit_on_a_card_and_primary_buttons_read_clearly():
    assert '[data-testid="stPlotlyChart"] { background: var(--fd-tile);' in ui.CSS
    assert 'button[kind="primary"] p' in ui.CSS


def test_one_series_has_no_legend_and_months_carry_the_year():
    import plotly.graph_objects as go
    fig = ui.style_fig(go.Figure(go.Scatter(x=[1], y=[1])))
    assert fig.layout.showlegend is False and fig.layout.xaxis.tickformat == "%b %Y"
    assert fig.layout.barcornerradius == 4


def test_month_ticks_sit_on_the_data_and_name_the_month_they_measure():
    import datetime as dt
    import plotly.graph_objects as go
    days = [dt.date(2026, 8, 31), dt.date(2026, 9, 30), dt.date(2026, 10, 31), dt.date(2026, 11, 30)]
    fig = ui.month_ticks(go.Figure(), days, extra=dt.date(2026, 12, 20))
    assert list(fig.layout.xaxis.ticktext) == ["Aug 2026", "Sep", "Oct", "Nov", "Dec 20"]
    assert len(fig.layout.xaxis.tickvals) == 5
    long = [dt.date(2026, 1, 31) + dt.timedelta(days=30 * i) for i in range(12)]
    assert len(ui.month_ticks(go.Figure(), long).layout.xaxis.tickvals) <= 6


def test_nothing_fades_in():
    assert "@keyframes" not in ui.CSS


def test_calculated_figures_wear_text_ink_not_the_data_color():
    assert ".ink-modeled { color: var(--fd-text); }" in ui.CSS


def test_no_pill_shapes():
    assert "999px" not in ui.CSS
    from engine.config import load_app

    assert int(str(load_app("corgi").brand.get("radius", "8px")).replace("px", "")) <= 8


def test_flag_rows_stack_by_their_own_width_not_the_window():
    assert "container-type: inline-size" in ui.CSS and "@container" in ui.CSS


def test_charts_keep_their_own_text_colors_in_dark():
    import plotly.graph_objects as go
    fig = ui.style_fig(go.Figure(go.Scatter(x=[1], y=[1])))
    assert fig.layout.xaxis.tickfont.color == ui.COLORS["muted"] and fig.layout.legend.font.color == ui.COLORS["soft"]
    assert '[data-testid="stButtonGroup"] button[aria-checked="true"]' in ui.CSS


def test_chart_series_use_ink_not_the_brand_accent():
    for kind in ("light", "dark"):
        assert ui.PALETTES[kind]["data"] != ui.PALETTES[kind]["accent"]
    ui.set_brand({"light": {"accent": "#ff5c00", "data": "#313030"}})
    try:
        assert ui.palette("light")["data"] == "#313030"
    finally:
        ui.set_brand({})
    assert '[aria-current="page"]' in ui.CSS


def test_a_limit_zone_does_not_stretch_the_axis():
    import plotly.graph_objects as go
    fig = ui.limit_line(go.Figure(go.Scatter(x=[1, 2, 3], y=[0.2, 0.25, 0.3])), 0.5, "Limit 50.0%")
    low, high = fig.layout.yaxis.range
    assert low < 0.2 and 0.5 < high < 0.7
    bars = go.Figure([go.Bar(x=["a", "b"], y=[0.4, 0.5]), go.Bar(x=["a", "b"], y=[0.2, 0.3])])
    bars.update_layout(barmode="stack")
    low, high = ui.limit_line(bars, 0.65, "Limit 65.0%").layout.yaxis.range
    assert low == 0 and 0.8 < high < 1.0


def test_month_ticks_can_be_thinned_for_narrow_charts():
    import datetime as dt
    import plotly.graph_objects as go
    days = [dt.date(2025, month, 28) for month in range(1, 13)] + [dt.date(2026, month, 28) for month in range(1, 12)]
    fig = ui.month_ticks(go.Figure(), days, most=4)
    assert len(fig.layout.xaxis.tickvals) <= 4
