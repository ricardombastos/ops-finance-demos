"""One cycle: load data, run the rules and forecasts, explain each flag, build Slack messages.

The app's "Run cycle" button and the scheduled job both call run_cycle().
Headless: python -m engine.cycle --app corgi --out out/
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
from engine.explain import Explanation, explain, flag_key, load_cache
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one flag cycle for a demo app.")
    parser.add_argument("--app", required=True)
    parser.add_argument("--out", default="out")
    parser.add_argument("--explain", default="template", choices=["template", "claude-cached", "claude-live"])
    args = parser.parse_args(argv)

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
