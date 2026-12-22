import datetime as dt
import re

from engine import charts, ui
from engine.config import repo_root

MONTHS = [dt.date(2026, 8, 31), dt.date(2026, 9, 30), dt.date(2026, 10, 31), dt.date(2026, 11, 30)]
POINTS = list(zip(MONTHS, [0.36, 0.40, 0.44, 0.473]))


def trend(**kwargs):
    args = {"unit": "pct", "limit": 0.5, "status": "forecast", "landing": dt.date(2026, 12, 20)}
    return charts.trend_card("Small business", POINTS, **{**args, **kwargs})


def test_nothing_in_the_repo_draws_with_plotly():
    for folder in ("engine", "apps"):
        for path in (repo_root() / folder).rglob("*.py"):
            assert "plotly" not in path.read_text(encoding="utf-8"), path
    assert "plotly" not in (repo_root() / "requirements.txt").read_text()


def test_trend_card_says_its_value_status_and_limit():
    html = trend()
    assert "47.3%" in html and "Limit 50.0%" in html and "At this rate" in html and "Illustrative data" in html
    assert 'class="gc-path"' in html          # the solid line
    assert 'class="gc-ahead"' in html         # the dotted path to the limit
    assert "Aug 2026" in html and "Dec 20" in html
    assert 'class="gc-ahead"' not in trend(status="ok", landing=None)


def test_plot_is_centered_with_equal_insets():
    assert re.search(r"\.gc-plot \{[^}]*margin: 0 var\(--gc-inset\)", charts.CSS)
    html = trend()
    path = re.search(r'class="gc-path" d="M([\d.]+),', html).group(1)
    assert float(path) == 0.0                 # starts at the left edge of the plot
    assert re.search(r'class="gc-ahead"[^>]* x2="100(\.0)?"', html)  # and the projection ends at the right edge


def test_scale_leaves_room_for_the_limit_band():
    low, high = charts.domain([0.36, 0.473], 0.5, "above")
    assert low < 0.36 and high > 0.5
    assert (high - 0.5) / (high - low) >= 0.14
    low, high = charts.domain([0.22, 0.24], 0.18, "below")
    assert (0.18 - low) / (high - low) >= 0.14


def test_curve_never_overshoots_its_points():
    curve = charts.sample_curve([(0, 10), (30, 10), (60, 90), (100, 90)])
    assert min(y for _, y in curve) >= 10 and max(y for _, y in curve) <= 90
    assert curve[0] == (0, 10) and curve[-1] == (100, 90)


def test_every_point_has_a_hover_reading():
    html = trend()
    assert html.count('class="gc-hit"') == 4 and html.count('class="gc-tip') == 4
    assert "Nov 2026" in html


def test_chart_text_is_escaped():
    assert "&lt;b&gt;" in charts.trend_card("<b>", POINTS, unit="pct")
    assert "&lt;b&gt;" in charts.meter_card("T", [{"name": "<b>", "value": 0.5, "limit": 0.6, "status": "ok"}], "pct")


def test_meters_share_one_limit_edge_and_put_the_closest_first():
    rows = [{"name": "D&O", "value": 0.3, "limit": 0.6, "status": "ok"},
            {"name": "Cyber", "value": 0.6, "limit": 0.65, "status": "forecast"}]
    html = charts.meter_card("Loss ratio by line", rows, "pct")
    assert "width:92.3%" in html and "width:50.0%" in html       # share of each line's own limit
    assert html.index("Cyber") < html.index("D&amp;O")
    assert "of 65.0%" in html


def test_columns_stack_known_and_expected_parts():
    html = charts.columns_card("Loss ratio", [("2026 Q1", 0.34, 0.74), ("2026 Q2", 0.18, 0.78)], "pct", 0.65,
                               ("Reported", "Still to come"))
    assert html.count('class="gc-col"') == 2 and "78%" in html and "Reported" in html and "Still to come" in html
    assert "Limit 65.0%" in html


def test_blocks_draw_one_block_per_flag():
    html = charts.blocks_card("Flags per run", [("Dec 7", 1, 2), ("Dec 14", 1, 3)])
    assert html.count('class="gc-block now"') == 2 and html.count('class="gc-block forecast"') == 5
    assert "Past limit" in html and "At this rate" in html


def test_payback_marks_the_month_it_breaks_even():
    points = [(month, -1e6 + month * 5e4) for month in range(1, 37)]
    html = charts.payback_card(points, 20)
    assert "Pays back in month 20" in html and "Month 1<" in html and "Month 36" in html and "Break-even" in html
    assert "Does not pay back" in charts.payback_card(points[:10], None)


def test_chart_css_uses_only_theme_colors():
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", charts.CSS)
    for name in re.findall(r"var\(--fd-([a-z-]+)\)", charts.CSS):
        assert f"--fd-{name}:" in ui.variables_css("dark"), name
    assert "@keyframes" not in charts.CSS and "999px" not in charts.CSS


def test_charts_are_shown_in_a_way_that_keeps_their_svg_lines(monkeypatch):
    seen = []
    monkeypatch.setattr(ui.st, "markdown", lambda markup, **kwargs: seen.append((markup, kwargs)))
    ui.chart("<svg></svg>")
    assert seen == [("<svg></svg>", {"unsafe_allow_html": True})]


def test_titles_say_what_the_chart_means():
    assert "Small business reaches its 50.0% limit around Dec 20" in trend()
    assert "Small business is past its 40.0% limit" in trend(limit=0.4, status="now", landing=None)
    assert "Small business is under its 60.0% limit" in trend(limit=0.6, status="ok", landing=None)
    assert "Broker is above its 18.0% floor" in charts.trend_card("Broker", POINTS, "pct", limit=0.18, breach="below", status="ok")
    assert "47.3% now, up from 36.0% in Aug 2026" in trend()


def test_mini_cards_say_how_much_changed():
    assert "+100% since Aug 2026" in charts.mini_card("Trucking", list(zip(MONTHS, [1e6, 1.2e6, 1.5e6, 2e6])), "usd")
    assert "+11.3 pts since Aug 2026" in charts.mini_card("Broker", POINTS, "pct")


def test_the_look_stays_quiet():
    css = charts.CSS + ui.CSS
    for loud in ("mask-image", "radial-gradient", "data:image"):
        assert loud not in css, loud


def test_only_what_is_past_a_limit_is_filled():
    assert "gc-fill" not in trend() and "gc-fill" not in charts.mini_card("Broker", POINTS, "pct")
    assert "gc-fill" not in charts.payback_card([(1, -5.0), (2, 1.0)], 2)
    assert trend(limit=0.4, status="now", landing=None).count('class="gc-fill"') == 1


def test_a_value_close_under_its_limit_is_labelled_below_the_line():
    assert 'gc-mark under' in trend(limit=0.48)
    assert 'gc-mark under' not in trend(limit=0.9)
