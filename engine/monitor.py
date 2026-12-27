"""What the agent is watching: every tracked series, the history of runs, and a log of one run."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from engine.config import AppConfig
from engine.cycle import CycleResult
from engine.rules import Flag, Rule, evaluate, limit_word
from engine.sources import DataSource, load_sql

STATUS_ORDER = {"now": 0, "forecast": 1, "ok": 2}
STATUS_WORDS = {"now": "Past limit", "forecast": "At this rate", "ok": "Within limit"}


@dataclass
class Tracked:
    rule_id: str
    label: str
    entity: str
    unit: str
    op: str
    actual: float
    limit: float
    headroom: float  # share of the limit still left; negative once past it
    status: str
    owner: str
    date_expected: date | None = None
    history: list[tuple[date, float]] = field(default_factory=list)

    @property
    def id(self) -> str:
        return f"{self.rule_id}:{self.entity}"


@dataclass
class Run:
    as_of: date
    checked: int
    now: int
    forecast: int
    new: list[str]
    cleared: list[str]
    crossed: list[str] = field(default_factory=list)  # warned about before, past the limit now


def _headroom(actual: float, limit: float, op: str) -> float:
    if not limit:
        return 0.0
    return (limit - actual) / limit if op == ">" else (actual - limit) / limit


def _series(rule: Rule, source: DataSource, app: str, as_of: date):
    frame = source.query(load_sql(app, rule.metric))
    if frame.empty:
        return
    frame["period"] = pd.to_datetime(frame["period"])
    frame = frame[frame["period"] <= pd.Timestamp(as_of)].sort_values("period")
    for entity, group in frame.groupby("entity", sort=True):
        valid = group[["period", "value"]].dropna()
        if not valid.empty:
            yield str(entity), valid


def tracked_series(rules: list[Rule], source: DataSource, app: str, as_of: date,
                   overrides: dict[str, float] | None = None, flags: list[Flag] | None = None) -> list[Tracked]:
    """One row per rule and entity, worst first."""
    if flags is None:
        flags = evaluate(rules, source, app, as_of, overrides)
    flagged = {(flag.rule_id, flag.entity): flag for flag in flags}
    rows: list[Tracked] = []
    for rule in rules:
        for entity, valid in _series(rule, source, app, as_of):
            actual = float(valid["value"].iloc[-1])
            limit = rule.limit_for(entity, overrides)
            flag = flagged.get((rule.id, entity))
            rows.append(Tracked(
                rule_id=rule.id, label=rule.label, entity=entity, unit=rule.unit, op=rule.op, actual=actual,
                limit=limit, headroom=_headroom(actual, limit, rule.op), status=flag.kind if flag else "ok",
                owner=rule.owner, date_expected=flag.date_expected if flag else None,
                history=[(stamp.date(), float(value)) for stamp, value in valid.tail(12).itertuples(index=False)
                         if not math.isnan(float(value))],
            ))
    return sorted(rows, key=lambda row: (STATUS_ORDER[row.status], row.date_expected or date.max, row.headroom))


def _months_back(day: date, months: int) -> date:
    stamp = pd.Timestamp(day) - pd.DateOffset(months=months)
    return stamp.date()


def run_history(rules: list[Rule], source: DataSource, app: str, as_of: date,
                overrides: dict[str, float] | None = None, runs: int = 8) -> list[Run]:
    """The same rules replayed on each earlier month, oldest first. Shows when each flag first fired."""
    history: list[Run] = []
    previous: set[str] | None = None
    past_before: set[str] = set()
    for back in range(runs - 1, -1, -1):
        day = _months_back(as_of, back)
        flags = evaluate(rules, source, app, day, overrides)
        checked = sum(1 for rule in rules for _ in _series(rule, source, app, day))
        current = {f"{flag.entity} · {flag.label}" for flag in flags}
        past = {f"{flag.entity} · {flag.label}" for flag in flags if flag.kind == "now"}
        history.append(Run(
            as_of=day, checked=checked,
            now=sum(flag.kind == "now" for flag in flags), forecast=sum(flag.kind == "forecast" for flag in flags),
            new=sorted(current - previous) if previous is not None else [],
            cleared=sorted(previous - current) if previous is not None else [],
            crossed=sorted((past - past_before) & previous) if previous is not None else [],
        ))
        previous, past_before = current, past
    return history


def _some(number: int, thing: str) -> str:
    return f"{number} {thing}{'' if number == 1 else 's'}"


def _ms(value: float) -> str:
    return "<1 ms" if value < 1 else f"{value:,.0f} ms"


def activity(result: CycleResult, tracked: list[Tracked], rules: list[Rule], cfg: AppConfig) -> list[tuple[str, str]]:
    """A plain log of the latest run: (step, what happened)."""
    now = [item for item in tracked if item.status == "now"]
    ahead = [item for item in tracked if item.status == "forecast"]
    lines = [
        ("Load", f"Read {_some(len(cfg.tables), 'table')} from {result.source_name.lower()} ({_ms(result.timings['load'])})."),
        ("Check", f"Ran {_some(len(rules), 'rule')} over {len(tracked)} series ({_ms(result.timings['flags'])})."),
    ]
    for item in now:
        lines.append(("Flag", f"{item.entity}, {item.label}: past its {limit_word(item.op)}."))
    for item in ahead:
        when = f" around {item.date_expected:%b} {item.date_expected.day}" if item.date_expected else ""
        lines.append(("Flag", f"{item.entity}, {item.label}: on pace to reach its {limit_word(item.op)}{when}."))
    if not result.flags:
        lines.append(("Flag", "Nothing is past a limit, and nothing is on pace to be."))
    sources = sorted({explanation.source_label for explanation in result.explanations.values()})
    if result.flags:
        lines.append(("Explain", f"Wrote {_some(len(result.flags), 'note')} ({', '.join(sources)}). "
                                 f"Every figure was checked against the flagged rows ({_ms(result.timings['explain'])})."))
        lines.append(("Draft", f"Drafted {_some(len(result.payloads), 'Slack message')} for {cfg.channel}, one per flag "
                               f"({_ms(result.timings['slack'])})."))
    lines.append(("Hold", "Nothing was sent. Messages wait for a person to approve, reassign or snooze."))
    return lines
