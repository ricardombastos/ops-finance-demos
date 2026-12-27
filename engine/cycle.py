"""One cycle: load data, run the rules and forecasts, explain each flag, build Slack messages.

The app's "Run cycle" button and the scheduled job both call run_cycle().
Headless: python -m engine.cycle --app corgi --out out/
To write the notes by hand: python -m engine.cycle --app corgi --notes
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import os
import time
from dataclasses import dataclass
from pathlib import Path

from engine.config import app_dir, load_app
from engine.explain import Explanation, explain, flag_key, foreign_numbers, load_cache
from engine.registry import sample_source
from engine.rules import Flag, evaluate, load_rules
from engine.slack import build_payload
from engine.sources import DataSource


@dataclass
class CycleResult:
    flags: list[Flag]
    explanations: dict[str, Explanation]
    payloads: list[dict]
    timings: dict[str, float]
    source_name: str = "Sample data"


def _client():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic

    return anthropic.Anthropic()


def run_cycle(
    app: str,
    source: DataSource | None = None,
    overrides: dict[str, float] | None = None,
    explain_mode: str = "claude-cached",
) -> CycleResult:
    config = load_app(app)
    timings: dict[str, float] = {}

    started = time.perf_counter()
    source = source or sample_source(app)
    timings["load"] = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    flags = evaluate(load_rules(app), source, app, config.as_of, overrides)
    timings["flags"] = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    cache = load_cache(app) if explain_mode == "claude-cached" else None
    client = _client() if explain_mode == "claude-live" else None
    explanations = {flag.id: explain(flag, explain_mode, cache=cache, client=client) for flag in flags}
    timings["explain"] = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    payloads = [build_payload(flag, explanations[flag.id], config.channel) for flag in flags]
    timings["slack"] = (time.perf_counter() - started) * 1000

    return CycleResult(flags, explanations, payloads, timings, getattr(source, "name", "Sample data"))


def _flag_json(flag: Flag) -> dict:
    record = dataclasses.asdict(flag)
    for key in ("date_expected", "as_of"):
        record[key] = record[key].isoformat() if record[key] else None
    return record


def _saved_notes(app: str) -> dict:
    path = app_dir(app) / "explanations.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except json.JSONDecodeError:
        return {}


def notes(app: str) -> list[dict]:
    """For every flag today: the key its note is saved under, the figures it may use, and whether the saved one is shown."""
    saved, rows = _saved_notes(app), []
    for flag in run_cycle(app, explain_mode="template").flags:
        key = flag_key(flag)
        text = str((saved.get(key) or {}).get("text", ""))
        foreign = foreign_numbers(text, flag)
        status = ("not written yet" if not text.strip() else "not used: it has an em dash" if "\u2014" in text
                  else f"not used: {', '.join(foreign)} is not in the data" if foreign else "used")
        rows.append({"key": key, "status": status, "figures": list(dict.fromkeys(flag.numbers())), "template": explain(flag, "template").text})
    return rows


def _print_notes(app: str) -> None:
    rows = notes(app)
    for row in rows:
        print(f"{row['key']}\n  {row['status']}\n  figures: {', '.join(row['figures'])}\n  template: {row['template'].replace(chr(10), ' ')}\n")
    old = sorted(set(_saved_notes(app)) - {row["key"] for row in rows})
    if old:
        print(f"{len(old)} saved note{'s' if len(old) > 1 else ''} no longer match{'' if len(old) > 1 else 'es'} a flag: {', '.join(old)}")
    print('Save each one in explanations.json as {"<key>": {"text": "..."}}. Use only the figures listed for it.')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one flag cycle for a demo app.")
    parser.add_argument("--app", required=True)
    parser.add_argument("--out", default="out")
    parser.add_argument("--explain", default="template", choices=["template", "claude-cached", "claude-live"])
    parser.add_argument("--notes", action="store_true", help="print each flag's key and figures, to write its note by hand")
    args = parser.parse_args(argv)
    if args.notes:
        _print_notes(args.app)
        return 0

    if args.explain == "claude-live" and _client() is None:
        print("claude-live needs ANTHROPIC_API_KEY. Nothing was run and the saved explanations are unchanged.",
              file=sys.stderr)
        return 1
    result = run_cycle(args.app, explain_mode=args.explain)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "flags.json").write_text(json.dumps([_flag_json(flag) for flag in result.flags], indent=2))
    (out / "slack_payloads.json").write_text(json.dumps(result.payloads, indent=2))
    if args.explain == "claude-live":
        path = app_dir(args.app) / "explanations.json"
        try:
            cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except json.JSONDecodeError:
            cache = {}
        cache.update({
            flag_key(flag): {"text": exp.text, "owner": exp.owner, "action": exp.action}
            for flag in result.flags
            if (exp := result.explanations[flag.id]).source == "claude-live"
        })
        path.write_text(json.dumps(cache, indent=2) + "\n", encoding="utf-8")
    print(f"{len(result.flags)} flags, {len(result.payloads)} Slack messages written to {out}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
