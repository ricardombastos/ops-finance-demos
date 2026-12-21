from datetime import date

from engine import monitor
from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source
from engine.rules import load_rules


def _corgi():
    cfg = load_app("corgi")
    source = sample_source("corgi")
    rules = load_rules("corgi")
    return cfg, source, rules


def test_every_rule_and_entity_is_tracked_with_a_status():
    cfg, source, rules = _corgi()
    result = run_cycle("corgi", source=source)
    tracked = monitor.tracked_series(rules, source, "corgi", cfg.as_of, flags=result.flags)
    assert {item.rule_id for item in tracked} == {rule.id for rule in rules}
    assert len(tracked) > len(result.flags)
    assert sum(item.status == "now" for item in tracked) == 1
    assert sum(item.status == "forecast" for item in tracked) == 3
    assert all(item.status in ("now", "forecast", "ok") for item in tracked)
    assert all(len(item.history) >= 3 for item in tracked)
    # worst first: past limit, then on pace, then the rest by least room
    assert [item.status for item in tracked[:4]] == ["now", "forecast", "forecast", "forecast"]


def test_headroom_is_negative_past_the_limit_and_positive_inside_it():
    cfg, source, rules = _corgi()
    result = run_cycle("corgi", source=source)
    tracked = monitor.tracked_series(rules, source, "corgi", cfg.as_of, flags=result.flags)
    past = next(item for item in tracked if item.status == "now")
    assert past.headroom < 0
    assert all(item.headroom > 0 for item in tracked if item.status == "ok")
    floor = next(item for item in tracked if item.op == "<")
    assert floor.headroom == (floor.actual - floor.limit) / floor.limit


def test_moving_a_limit_moves_the_tracked_limit():
    cfg, source, rules = _corgi()
    tracked = monitor.tracked_series(rules, source, "corgi", cfg.as_of, overrides={"trucking_frequency": 30.0})
    assert {item.limit for item in tracked if item.rule_id == "trucking_frequency"} == {30.0}


def test_run_history_is_oldest_first_and_ends_on_today():
    cfg, source, rules = _corgi()
    runs = monitor.run_history(rules, source, "corgi", cfg.as_of, runs=6)
    assert len(runs) == 6
    assert [run.as_of for run in runs] == sorted(run.as_of for run in runs)
    assert runs[-1].as_of == cfg.as_of and runs[-2].as_of == date(2026, 11, 14)
    assert (runs[-1].now, runs[-1].forecast) == (1, 3)
    assert runs[0].new == [] and runs[0].cleared == []
    assert all(run.checked > 0 for run in runs)
    assert runs[0].now + runs[0].forecast < runs[-1].now + runs[-1].forecast


def test_activity_says_what_was_done_and_that_nothing_was_sent():
    cfg, source, rules = _corgi()
    result = run_cycle("corgi", source=source)
    tracked = monitor.tracked_series(rules, source, "corgi", cfg.as_of, flags=result.flags)
    lines = monitor.activity(result, tracked, rules, cfg)
    text = " ".join(detail for _, detail in lines)
    assert f"{len(tracked)} series" in text and f"{len(rules)} rules" in text
    assert "Nothing was sent" in text and cfg.channel in text
    assert len(lines) >= 5
