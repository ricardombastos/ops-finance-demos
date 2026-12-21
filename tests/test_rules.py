from datetime import date

import pandas as pd
import pytest

from engine import rules as rules_module
from engine.rules import Rule, evaluate, fmt
from engine.sources import SampleDuckDB

AS_OF = date(2026, 12, 14)
MONTHS = pd.to_datetime(["2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"])


def make_source(series: dict[str, list[float]]) -> SampleDuckDB:
    rows = [
        {"period": month, "entity": entity, "value": value}
        for entity, values in series.items()
        for month, value in zip(MONTHS, values)
    ]
    return SampleDuckDB({"m": pd.DataFrame(rows)})


@pytest.fixture(autouse=True)
def fake_sql(monkeypatch):
    monkeypatch.setattr(rules_module, "load_sql", lambda app, name: "SELECT period, entity, value FROM m ORDER BY period")


def rule(**overrides) -> Rule:
    base = dict(
        id="loss_ratio", label="Loss ratio", metric="m", unit="pct", op=">", threshold=0.65,
        thresholds={}, forecast_horizon_days=120, severity="high", owner="@lead", action="Review pricing",
    )
    base.update(overrides)
    return Rule(**base)


RISING = [0.50, 0.52, 0.54, 0.56, 0.58, 0.60]
CALM = [0.40, 0.41, 0.40, 0.39, 0.40, 0.40]
OVER = [0.60, 0.62, 0.64, 0.66, 0.68, 0.70]


def test_now_flag_fires():
    flags = evaluate([rule()], make_source({"cyber": OVER}), "x", AS_OF)
    assert [(f.kind, f.entity, f.severity) for f in flags] == [("now", "cyber", "high")]
    assert flags[0].actual == pytest.approx(0.70)
    assert flags[0].id == "loss_ratio:cyber:now"
    assert len(flags[0].evidence_rows) == 6


def test_forecast_flag_fires_with_medium_cap():
    flags = evaluate([rule()], make_source({"cyber": RISING}), "x", AS_OF)
    assert len(flags) == 1
    flag = flags[0]
    assert (flag.kind, flag.severity) == ("forecast", "medium")
    assert flag.date_expected > AS_OF
    assert flag.projected is not None


def test_watch_rule_forecast_stays_watch():
    flags = evaluate([rule(severity="watch")], make_source({"cyber": RISING}), "x", AS_OF)
    assert flags[0].severity == "watch"


def test_override_changes_threshold():
    source = make_source({"cyber": RISING})
    assert evaluate([rule()], source, "x", AS_OF, overrides={"loss_ratio": 0.55})[0].kind == "now"


def test_entity_threshold_override():
    flags = evaluate([rule(thresholds={"do": 0.55})], make_source({"do": RISING, "gl": CALM}), "x", AS_OF)
    assert [(f.entity, f.kind, f.threshold) for f in flags] == [("do", "now", 0.55)]


def test_below_operator():
    falling = [0.30, 0.28, 0.26, 0.24, 0.22, 0.17]
    flags = evaluate([rule(op="<", threshold=0.18)], make_source({"direct": falling}), "x", AS_OF)
    assert flags[0].kind == "now"


def test_sort_order():
    source = make_source({"a_forecast": RISING, "b_now": OVER})
    flags = evaluate([rule(severity="medium"), rule(id="other", severity="high")], source, "x", AS_OF)
    assert [(f.severity, f.kind) for f in flags] == [("high", "now"), ("medium", "now"), ("medium", "forecast"), ("medium", "forecast")]


def test_no_flags_on_clean_series():
    assert evaluate([rule()], make_source({"gl": CALM}), "x", AS_OF) == []


def test_nan_latest_value_is_skipped():
    values = RISING[:-1] + [float("nan")]
    flags = evaluate([rule()], make_source({"cyber": values}), "x", AS_OF)
    assert all(f.kind == "forecast" for f in flags)


def test_fmt_units():
    assert fmt(0.673, "pct") == "67.3%"
    assert fmt(18400, "usd") == "$18.4K"
    assert fmt(1_200_000, "usd") == "$1.2M"
    assert fmt(950, "usd") == "$950"
    assert fmt(2.4, "ratio") == "2.40x"
    assert fmt(1240, "count") == "1,240"
    assert fmt(6.26, "rate") == "6.3"


def test_flag_numbers_are_formatted():
    flag = evaluate([rule()], make_source({"cyber": OVER}), "x", AS_OF)[0]
    assert "70.0%" in flag.numbers() and "65.0%" in flag.numbers()


def test_load_rules_reads_yaml(tmp_path, monkeypatch):
    app = tmp_path / "apps" / "demo"
    app.mkdir(parents=True)
    (app / "rules.yaml").write_text(
        "rules:\n  - id: r1\n    label: L\n    metric: m\n    unit: pct\n    op: '>'\n    threshold: 0.5\n"
        "    severity: high\n    owner: '@o'\n    action: Do it\n"
    )
    monkeypatch.setattr(rules_module, "app_dir", lambda name: app)
    loaded = rules_module.load_rules("demo")
    assert loaded[0].id == "r1" and loaded[0].forecast_horizon_days is None and loaded[0].thresholds == {}


def test_fmt_negative_dollars_put_the_sign_first():
    from engine.rules import fmt

    assert fmt(-654_740, "usd") == "-$654.7K"
    assert fmt(-1_200_000, "usd") == "-$1.2M"
    assert fmt(-950, "usd") == "-$950"


def test_override_shifts_each_entitys_own_limit():
    from engine.rules import Rule

    r = Rule(id="lr", label="LR", metric="m", unit="pct", op=">", threshold=0.65, severity="high", owner="@o",
             action="a", thresholds={"Trucking": 0.72}, forecast_horizon_days=0, entity_label="Line")
    assert r.limit_for("Cyber") == 0.65 and r.limit_for("Trucking") == 0.72
    moved = {"lr": 0.63}
    assert r.limit_for("Cyber", moved) == pytest.approx(0.63)
    assert r.limit_for("Trucking", moved) == pytest.approx(0.70)
