import json
import subprocess
import sys

import pytest

from engine.cycle import run_cycle

pytestmark = pytest.mark.corgi


def test_cycle_returns_all_parts():
    result = run_cycle("corgi", explain_mode="template")
    assert set(result.timings) == {"load", "flags", "explain", "slack"}
    assert len(result.payloads) == len(result.flags) > 0
    assert set(result.explanations) == {flag.id for flag in result.flags}


def test_cycle_applies_overrides():
    base = run_cycle("corgi", explain_mode="template")
    loose = run_cycle("corgi", explain_mode="template", overrides={"trucking_frequency": 99.0})
    assert len(loose.flags) < len(base.flags)


def test_cli_writes_files(tmp_path):
    done = subprocess.run(
        [sys.executable, "-m", "engine.cycle", "--app", "corgi", "--out", str(tmp_path), "--explain", "template"],
        capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr
    flags = json.loads((tmp_path / "flags.json").read_text())
    payloads = json.loads((tmp_path / "slack_payloads.json").read_text())
    assert len(flags) == len(payloads) > 0
    assert {"id", "severity", "entity", "actual", "threshold"} <= set(flags[0])


class _FakeClient:
    class messages:  # noqa: N801
        @staticmethod
        def create(**kwargs):
            class Block:
                type, text = "text", "It is up.\nIt keeps rising."
            return type("Response", (), {"content": [Block()]})()


def _point_cache_at(tmp_path, monkeypatch):
    import engine.cycle as cycle

    (tmp_path / "explanations.json").write_text('{"keep": {"text": "kept"}}')
    monkeypatch.setattr(cycle, "app_dir", lambda app: tmp_path)
    return cycle


def test_live_mode_without_a_key_fails_and_leaves_the_cache_alone(tmp_path, monkeypatch, capsys):
    import json

    cycle = _point_cache_at(tmp_path, monkeypatch)
    monkeypatch.setattr(cycle, "_client", lambda: None)
    assert cycle.main(["--app", "corgi", "--explain", "claude-live", "--out", str(tmp_path / "out")]) != 0
    assert json.loads((tmp_path / "explanations.json").read_text()) == {"keep": {"text": "kept"}}
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_live_mode_adds_to_the_cache_instead_of_replacing_it(tmp_path, monkeypatch):
    import json

    cycle = _point_cache_at(tmp_path, monkeypatch)
    monkeypatch.setattr(cycle, "_client", lambda: _FakeClient())
    assert cycle.main(["--app", "corgi", "--explain", "claude-live", "--out", str(tmp_path / "out")]) == 0
    cache = json.loads((tmp_path / "explanations.json").read_text())
    assert cache["keep"] == {"text": "kept"} and len(cache) == 5


def test_notes_lists_what_each_note_may_say_and_which_saved_ones_are_used(tmp_path, monkeypatch, capsys):
    """Writing the notes by hand needs the exact key and the exact figures. This prints both, and runs without a key."""
    cycle = _point_cache_at(tmp_path, monkeypatch)
    flags = run_cycle("corgi", explain_mode="template").flags
    good, bad = (cycle.flag_key(flag) for flag in flags[:2])
    (tmp_path / "explanations.json").write_text(json.dumps({good: {"text": "It is rising."}, bad: {"text": "It is 123.4% now."}, "old:x:now:1": {"text": "gone"}}))
    rows = {row["key"]: row for row in cycle.notes("corgi")}
    assert len(rows) == len(flags) and rows[good]["status"] == "used"
    assert rows[bad]["status"] == "not used: 123.4% is not in the data"
    assert {row["status"] for key, row in rows.items() if key not in (good, bad)} == {"not written yet"}
    assert all(row["figures"] and row["template"] for row in rows.values())
    assert cycle.main(["--app", "corgi", "--notes"]) == 0
    printed = capsys.readouterr().out
    assert good in printed and "1 saved note no longer matches a flag: old:x:now:1" in printed
