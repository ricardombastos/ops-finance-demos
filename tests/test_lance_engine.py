"""Engine behavior the Lance demo needed. Each one works for every demo."""
from datetime import date

import pandas as pd
import pytest

from engine import charts, monitor, slack, ui
from engine.config import load_app
from engine.explain import explain
from engine.registry import sample_source
from engine.rules import fmt, load_rules
from engine.sources import CsvUpload, SchemaError
from tests.helpers import forecast_flag, now_flag


def test_durations_read_as_words():
    assert fmt(26.0, "days") == "26 days"
    assert fmt(17.46, "days") == "17.5 days"
    assert fmt(10.29, "weeks") == "10.3 weeks"


SCHEMA = {"hotels": ["hotel_id", "signed_date", "live_date"]}
SAMPLE = {"hotels": pd.DataFrame({"hotel_id": ["a", "b"], "signed_date": pd.to_datetime(["2026-01-02", "2026-01-05"]),
                                  "live_date": pd.to_datetime(["2026-01-20", None])})}


def test_a_date_that_can_be_blank_in_the_sample_can_be_blank_in_an_upload():
    source = CsvUpload({"hotels": b"hotel_id,signed_date,live_date\na,2026-01-02,\nb,2026-01-03,2026-01-19\n"}, SCHEMA, SAMPLE)
    assert source.query("SELECT COUNT(*) AS n FROM hotels WHERE live_date IS NULL")["n"].iloc[0] == 1


@pytest.mark.parametrize("row", [b"a,,2026-01-19", b"a,2026-01-02,soon"])
def test_a_missing_required_date_or_a_word_is_still_refused(row):
    with pytest.raises(SchemaError):
        CsvUpload({"hotels": b"hotel_id,signed_date,live_date\n" + row + b"\n"}, SCHEMA, SAMPLE)


def test_a_brand_heading_font_is_loaded():
    ui.set_brand({"heading_font": "Newsreader", "heading_weight": 400})
    assert "family=Newsreader" in ui.brand_css()
    ui.set_brand({"heading_font": "Geist"})
    assert "fonts.googleapis.com" not in ui.brand_css()


def test_a_meter_card_can_say_what_its_bars_mean():
    rows = [{"name": "One pair", "value": 10.3, "limit": 8.0, "status": "now"}]
    assert "Weeks until the last hotel is live" in charts.meter_card("T", rows, "weeks", "Weeks until the last hotel is live")
    assert "Share of each limit used" in charts.meter_card("T", rows, "weeks")


def test_a_limit_in_days_reads_as_an_adjective():
    from engine.rules import fmt_limit
    assert fmt_limit(21, "days") == "21-day" and fmt_limit(0.65, "pct") == "65.0%"
    card = charts.trend_card("Older phone system", [("2026-10-31", 23.0), ("2026-11-30", 26.25)], "days", limit=21, status="now")
    assert "past its 21-day limit" in card and "Limit 21 days" in card


def test_an_explanation_may_use_the_number_without_its_unit():
    from engine.explain import allowed_numbers_only
    from tests.helpers import now_flag
    flag = now_flag(unit="days", actual=26.25, threshold=21.0, evidence_rows=[{"period": "2026-11-30", "entity": "x", "value": 26.25}])
    assert allowed_numbers_only("It now takes 26.2 days against a 21-day limit.", flag)
    assert not allowed_numbers_only("It now takes 37.4 days.", flag)


def test_small_cards_never_show_a_silly_or_empty_change():
    days = ["2025-12-31", "2026-11-30"]
    assert "up from 2 in Dec 2025" in charts.mini_card("Hotels live", list(zip(days, [2, 44])), "count")
    assert "up from 0 in Dec 2025" in charts.mini_card("Waiting", list(zip(days, [0, 4])), "count")
    assert "up from $7.2K in Dec 2025" in charts.mini_card("Billed", list(zip(days, [7_184, 147_128])), "usd")
    assert "+100% since Dec 2025" in charts.mini_card("Billed", list(zip(days, [1e6, 2e6])), "usd")


def test_small_cards_say_the_data_is_illustrative():
    assert "Illustrative data" in charts.mini_grid([charts.mini_card("A", [("2026-10-31", 1), ("2026-11-30", 2)], "count")])


def test_a_meter_says_its_unit_once():
    rows = [{"name": "One pair", "value": 8.67, "limit": 6.0, "status": "now"}]
    assert "8.7 <span>of 6 weeks</span>" in charts.meter_card("T", rows, "weeks")


def _line(flag):
    return slack.build_payload(flag, explain(flag), "#c")["blocks"][1]["text"]["text"].split("\n")[0]


def test_slack_writes_the_limit_as_a_person_would():
    assert _line(now_flag(actual=26.2, threshold=21.0, unit="days")) == "*26.2 days* against a 21-day limit."


def test_a_floor_is_called_a_floor():
    falling = forecast_flag(op="<", actual=0.693, threshold=0.65, unit="pct", date_expected=date(2027, 2, 21))
    assert _line(falling) == "*Now 69.3%*, floor 65.0%. Expected to reach it around Feb 21."
    assert ui.limit_text(falling) == "floor 65.0% around Feb\u00a021"


def test_the_pace_icon_points_the_way_the_number_moves():
    assert ui.ICONS["fall"] in ui.status_html("forecast", "<") and ui.ICONS["trend"] in ui.status_html("forecast", ">")
    points = [("2026-09-30", 0.76), ("2026-10-31", 0.72), ("2026-11-30", 0.69)]
    card = charts.trend_card("Calls", points, "pct", 0.65, breach="below", status="forecast")
    assert ui.ICONS["fall"] in card


def test_a_run_says_when_a_warning_became_a_breach():
    cfg, rules = load_app("lance"), load_rules("lance")
    runs = monitor.run_history(rules, sample_source("lance"), "lance", cfg.as_of, runs=3)
    crossed = [run for run in runs if run.crossed]
    assert [run.as_of.month for run in crossed] == [11] and "Older phone system" in crossed[0].crossed[0]
    assert "Now past: Older phone system" in ui.runs_table_html(runs)


def test_dark_mode_reaches_panels_switches_and_the_bot():
    css = ui.CSS
    for part in ('[data-testid="stPopoverBody"] p', '[data-testid="stRadioOption"]', '[data-testid="stCheckbox"] label',
                 '[data-testid="stSidebarCollapseButton"] span', '[data-testid="stFileUploaderDropzone"] button *'):
        assert part in css, part
    assert "color:#ffffff;\n    display:flex" not in slack.CSS  # initials on the brand color follow the button text color
