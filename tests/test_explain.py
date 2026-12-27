from types import SimpleNamespace

from engine.explain import allowed_numbers_only, explain, flag_key, foreign_numbers
from tests.helpers import forecast_flag, now_flag


class FakeClient:
    def __init__(self, text=None, error=None):
        self.text, self.error = text, error
        self.messages = SimpleNamespace(create=self.create)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.text)])


def test_template_now_text():
    exp = explain(now_flag(), "template")
    assert exp.text == (
        "Loss ratio for cyber is 70.0%, past its 65.0% limit as of Dec 14.\n"
        "Last 6 periods: 60.0% to 70.0%."
    )
    assert (exp.owner, exp.action, exp.source) == ("@underwriting-lead", "Review rate adequacy", "template")


def test_template_forecast_text():
    exp = explain(forecast_flag(), "template")
    assert exp.text == (
        "At this rate, Loss ratio for cyber reaches 65.0% around Feb 14 (now 60.0%, projected 68.8%).\n"
        "Last 6 periods: 50.0% to 60.0%."
    )


def test_the_template_calls_a_floor_a_floor():
    flag = now_flag(op="<", threshold=0.90, actual=0.88)
    assert explain(flag, "template").text.startswith("Loss ratio for cyber is 88.0%, below its 90.0% floor as of Dec 14.")


def test_a_price_keeps_its_dollar_sign_and_cents():
    flag = now_flag(unit="price", threshold=3.3, actual=3.684, evidence_rows=[])
    assert explain(flag, "template").text == "Loss ratio for cyber is $3.68, past its $3.30 limit as of Dec 14."


def test_the_figure_that_is_not_in_the_data_is_named():
    assert foreign_numbers("It was 60.0%, then 99.9%.", now_flag()) == ["99.9%"]
    assert foreign_numbers("It was 60.0%, now 70.0%.", now_flag()) == []


def test_template_numbers_are_allowed():
    for flag in (now_flag(), forecast_flag()):
        assert allowed_numbers_only(explain(flag, "template").text, flag)


def test_foreign_number_is_rejected():
    assert not allowed_numbers_only("Loss ratio hit 99.9% after a $4.2M claim.", now_flag())


def test_cached_hit_and_miss():
    flag = now_flag()
    cache = {flag_key(flag): {"text": "Cyber is at 70.0% against a 65.0% limit.", "owner": "@x", "action": "Act"}}
    hit = explain(flag, "claude-cached", cache=cache)
    assert (hit.source, hit.text, hit.owner) == ("claude-cached", "Cyber is at 70.0% against a 65.0% limit.", "@x")
    moved = now_flag(threshold=0.60)
    assert explain(moved, "claude-cached", cache=cache).source == "template"


def test_cached_entry_with_foreign_number_falls_back():
    flag = now_flag()
    cache = {flag_key(flag): {"text": "Cyber is at 88.0%.", "owner": "@x", "action": "Act"}}
    assert explain(flag, "claude-cached", cache=cache).source == "template"


def test_live_output_with_foreign_number_falls_back():
    client = FakeClient(text="Cyber is at 70.0% after a $99.9K claim.")
    assert explain(now_flag(), "claude-live", client=client).source == "template"


def test_live_ok():
    client = FakeClient(text="Cyber loss ratio is 70.0%, above the 65.0% limit.\nIt rose from 60.0% over 6 periods.")
    exp = explain(now_flag(), "claude-live", client=client)
    assert exp.source == "claude-live"
    assert client.calls[0]["model"] == "claude-haiku-5-5"


def test_live_error_falls_back():
    assert explain(now_flag(), "claude-live", client=FakeClient(error=RuntimeError("down"))).source == "template"


def test_live_em_dash_falls_back():
    client = FakeClient(text="Cyber is at 70.0% \u2014 above the 65.0% limit.")
    assert explain(now_flag(), "claude-live", client=client).source == "template"
