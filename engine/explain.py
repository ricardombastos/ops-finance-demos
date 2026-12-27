"""Agent step: a two-line explanation, an owner and an action for each flag.

Three modes. "template" is deterministic. "claude-cached" reads text Claude wrote ahead of
time for the exact same numbers. "claude-live" calls Claude (local use only). Any model
text that contains a figure the engine did not produce is thrown away for the template.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from engine.config import app_dir
from engine.rules import Flag, fmt, fmt_limit, limit_word

MODEL = "claude-haiku-5-5"
NUMBER = re.compile(r"\$?\d[\d,]*(?:\.\d+)?[%KMBx]?")
SOURCE_LABELS = {
    "template": "Template",
    "claude-cached": "Written by Claude from the flagged rows",
    "claude-live": "Written by Claude from the flagged rows",
}


@dataclass(frozen=True)
class Explanation:
    text: str
    owner: str
    action: str
    source: str

    @property
    def source_label(self) -> str:
        return SOURCE_LABELS[self.source]


def flag_key(flag: Flag) -> str:
    digest = hashlib.sha1("|".join(flag.numbers()).encode()).hexdigest()[:10]
    return f"{flag.id}:{digest}"


def _day(value) -> str:
    return f"{value:%b} {value.day}"


def _template(flag: Flag) -> str:
    actual, limit = fmt(flag.actual, flag.unit), fmt(flag.threshold, flag.unit)
    if flag.kind == "forecast":
        first = (
            f"At this rate, {flag.label} for {flag.entity} reaches {limit} around {_day(flag.date_expected)} "
            f"(now {actual}, projected {fmt(flag.projected, flag.unit)})."
        )
    else:
        side = "past" if flag.op == ">" else "below"
        first = f"{flag.label} for {flag.entity} is {actual}, {side} its {fmt_limit(flag.threshold, flag.unit)} {limit_word(flag.op)} as of {_day(flag.as_of)}."
    values = [row["value"] for row in flag.evidence_rows if isinstance(row.get("value"), (int, float))]
    if not values:
        return first
    return f"{first}\nLast {len(values)} periods: {fmt(values[0], flag.unit)} to {fmt(values[-1], flag.unit)}."


def foreign_numbers(text: str, flag: Flag) -> list[str]:
    """The figures in the text that the engine did not produce (dates and counts aside)."""
    allowed = set(flag.numbers()) | {part for number in flag.numbers() for part in NUMBER.findall(number)}
    found = []
    for token in NUMBER.findall(text):
        token = token.rstrip(".,")
        if token in allowed:
            continue
        if token.isdigit() and (int(token) <= 31 or 2000 <= int(token) <= 2100):
            continue  # a day of the month, a period count or a year
        found.append(token)
    return found


def allowed_numbers_only(text: str, flag: Flag) -> bool:
    return not foreign_numbers(text, flag)


def _usable(text: str, flag: Flag) -> bool:
    return bool(text.strip()) and "\u2014" not in text and allowed_numbers_only(text, flag)


def _ask_claude(flag: Flag, client) -> str:
    facts = {
        "metric": flag.label,
        "entity": flag.entity,
        "kind": "already past the limit" if flag.kind == "now" else "projected to reach the limit",
        "actual": fmt(flag.actual, flag.unit),
        "limit": fmt(flag.threshold, flag.unit),
        "projected": fmt(flag.projected, flag.unit) if flag.projected is not None else None,
        "expected_date": _day(flag.date_expected) if flag.date_expected else None,
        "as_of": _day(flag.as_of),
        "recent_values": [fmt(row["value"], flag.unit) for row in flag.evidence_rows
                          if isinstance(row.get("value"), (int, float))],
    }
    response = client.messages.create(
        model=MODEL,
        max_tokens=200,
        system=(
            "You write flag notes for a finance and operations team. Write exactly two short plain "
            "sentences on two lines: what happened, then the trend. Use only the figures given, written "
            "exactly as given. Do not add causes, advice or any other number. Do not use em dashes."
        ),
        messages=[{"role": "user", "content": json.dumps(facts)}],
    )
    return "".join(block.text for block in response.content if getattr(block, "type", "") == "text").strip()


def explain(flag: Flag, mode: str = "template", cache: dict[str, dict] | None = None, client=None) -> Explanation:
    fallback = Explanation(_template(flag), flag.owner, flag.action, "template")
    if mode == "claude-cached":
        entry = (cache or {}).get(flag_key(flag))
        if entry and _usable(entry.get("text", ""), flag):
            return Explanation(entry["text"], entry.get("owner", flag.owner), entry.get("action", flag.action),
                               "claude-cached")
        return fallback
    if mode == "claude-live" and client is not None:
        try:
            text = _ask_claude(flag, client)
        except Exception:
            return fallback
        if _usable(text, flag):
            return Explanation(text, flag.owner, flag.action, "claude-live")
    return fallback


def load_cache(app: str) -> dict[str, dict]:
    path = app_dir(app) / "explanations.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except json.JSONDecodeError:
        return {}
