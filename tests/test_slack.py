import inspect

from engine import slack
from engine.explain import explain
from engine.slack import build_payload, render_preview
from tests.helpers import forecast_flag, now_flag


def payload(flag=None):
    flag = flag or now_flag()
    return build_payload(flag, explain(flag, "template"), "#strategic-projects-weekly")


def test_payload_shape():
    p = payload()
    assert p["channel"] == "#strategic-projects-weekly"
    assert [block["type"] for block in p["blocks"]] == ["header", "section", "context", "actions"]
    assert [el["action_id"] for el in p["blocks"][3]["elements"]] == ["approve", "reassign", "snooze"]
    assert p["blocks"][0]["text"]["text"] == "Action needed \u00b7 Loss ratio \u00b7 cyber"
    assert "70.0%" in p["blocks"][1]["text"]["text"]
    assert "Illustrative data" in p["blocks"][2]["elements"][0]["text"]


def test_forecast_header_word():
    assert payload(forecast_flag())["blocks"][0]["text"]["text"].startswith("Heads up")


def test_payload_has_no_network():
    source = inspect.getsource(slack)
    for word in ("requests", "urllib", "http.client", "httpx", "webhook", "socket"):
        assert word not in source


def test_preview_contains_buttons():
    html = render_preview([payload()], "Portfolio monitor")
    for word in ("Approve", "Reassign", "Snooze", "Portfolio monitor", "#strategic-projects-weekly"):
        assert word in html


def test_preview_caps_at_ten():
    html = render_preview([payload()] * 12, "Portfolio monitor")
    assert html.count('class="msg"') == 10
    assert "and 2 more flags" in html


def test_preview_escapes_html():
    flag = now_flag(entity="<script>x</script>")
    assert "<script>x" not in render_preview([payload(flag)], "Bot")


def test_preview_empty():
    assert "No flags" in render_preview([], "Bot")


def test_preview_keeps_underscores_in_names():
    html = render_preview([payload(now_flag(entity="tech_eo"))], "Bot")
    assert "tech_eo" in html
    assert "<i>Suggested: Review rate adequacy</i>" in html


def test_preview_shows_status_instead_of_buttons():
    flag = now_flag()
    html = render_preview([payload(flag)], "Bot", statuses={flag.id: "Approved"})
    assert "Approved" in html and "Reassign" not in html


def test_payload_carries_fields_and_a_primary_button():
    p = payload(forecast_flag())
    fields = [field["text"] for field in p["blocks"][1]["fields"]]
    assert any(text.startswith("*Now*") for text in fields) and any(text.startswith("*Limit*") for text in fields)
    assert any(text.startswith("*Expected*") for text in fields) and any(text.startswith("*Owner*") for text in fields)
    assert p["blocks"][3]["elements"][0]["style"] == "primary"


def test_owner_is_named_once():
    assert "owner" not in payload()["blocks"][2]["elements"][0]["text"].lower()


def test_preview_looks_like_a_slack_channel():
    html = render_preview([payload()], "Portfolio monitor")
    for piece in ('class="s-fields"', 'class="btn primary"', 'class="composer"', "Preview only", ">APP<", "Today"):
        assert piece in html
    assert 'class="slack dark"' in render_preview([payload()], "Bot", dark=True)
