"""The shared frame: limits start untouched, and a broken screen does not take the app down."""
from streamlit.testing.v1 import AppTest


def _limits_script():
    import streamlit as st

    from engine.rules import Rule
    from engine.shell import _pick_limits

    rules = [
        Rule(id=f"r{i}", label=f"Rule {i}", metric="m", unit=unit, op=">", threshold=threshold, severity="high",
             owner="@o", action="a", thresholds={}, forecast_horizon_days=0, entity_label="E")
        for i, (unit, threshold) in enumerate([("pct", 0.655), ("pct", 0.125), ("pct", 1.6), ("ratio", 6.0),
                                               ("ratio", 2.55), ("rate", 22.0), ("rate", 0.4), ("rate", 250.0),
                                               ("usd", 1_250_000.0), ("count", 7.0)])
    ]
    st.json(_pick_limits(rules))


def test_no_limit_is_overridden_until_someone_moves_it():
    app = AppTest.from_function(_limits_script, default_timeout=30)
    app.run()
    assert not app.exception, app.exception
    assert app.json[0].value == "{}"


def _broken_page_script():
    import streamlit as st

    from engine.shell import PageDef, _bind

    def boom(ctx):
        raise IndexError("single positional indexer is out-of-bounds")

    _bind(PageDef("x", "X", boom), None)()
    st.write("still here")


def test_a_screen_that_cannot_draw_shows_a_message_not_a_crash():
    app = AppTest.from_function(_broken_page_script, default_timeout=30)
    app.run()
    assert not app.exception
    assert any("could not be drawn" in error.value for error in app.error)
    assert any("still here" in str(m.value) for m in app.markdown)
