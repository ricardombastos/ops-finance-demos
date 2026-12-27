"""Config-driven flags: what is past its limit now, and what will be at this rate."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import pandas as pd
import yaml

from engine.config import app_dir
from engine.forecast import project
from engine.sources import DataSource, load_sql

SEVERITY_ORDER = {"high": 0, "medium": 1, "watch": 2}
KIND_ORDER = {"now": 0, "forecast": 1}


def fmt(value: float, unit: str) -> str:
    if unit == "pct":
        return f"{value * 100:.1f}%"
    if unit == "usd":
        sign, magnitude = ("-" if value < 0 else ""), abs(value)
        if magnitude >= 1_000_000_000:
            return f"{sign}${magnitude / 1_000_000_000:.1f}B"
        if magnitude >= 1_000_000:
            return f"{sign}${magnitude / 1_000_000:.1f}M"
        if magnitude >= 1_000:
            return f"{sign}${magnitude / 1_000:.1f}K"
        return f"{sign}${magnitude:,.0f}"
    if unit == "price":  # one of something, to the cent; usd is for totals
        return f"{'-' if value < 0 else ''}${abs(value):,.2f}"
    if unit == "ratio":
        return f"{value:.2f}x"
    if unit in ("days", "weeks"):
        return f"{f'{value:.1f}'.removesuffix('.0')} {unit}"
    if unit == "count":
        return f"{value:,.0f}"
    return f"{value:.1f}"


def limit_word(op: str) -> str:
    """A number that must stay under something has a limit; one that must stay over it has a floor."""
    return "limit" if op == ">" else "floor"


def fmt_limit(value: float, unit: str) -> str:
    """A value written in front of the word it describes: "21-day" limit, "65.0%" floor."""
    text = fmt(value, unit)
    return text.replace(" ", "-").removesuffix("s") if unit in ("days", "weeks") else text


@dataclass(frozen=True)
class Rule:
    id: str
    label: str
    metric: str
    unit: str
    op: str
    threshold: float
    severity: str
    owner: str
    action: str
    thresholds: dict[str, float] = field(default_factory=dict)
    forecast_horizon_days: int | None = None
    entity_label: str = ""

    def limit_for(self, entity: str, overrides: dict[str, float] | None = None) -> float:
        """The limit for one entity. An override moves the rule's base limit, and every
        entity's own limit moves by the same amount."""
        limit = self.thresholds.get(entity, self.threshold)
        if overrides and self.id in overrides:
            limit += float(overrides[self.id]) - self.threshold
        return limit


@dataclass
class Flag:
    id: str
    rule_id: str
    kind: str
    severity: str
    entity: str
    label: str
    unit: str
    actual: float
    threshold: float
    projected: float | None
    date_expected: date | None
    as_of: date
    evidence_rows: list[dict]
    owner: str
    action: str
    op: str = ">"

    def numbers(self) -> list[str]:
        values = [fmt(self.actual, self.unit), fmt(self.threshold, self.unit)]
        if self.projected is not None:
            values.append(fmt(self.projected, self.unit))
        values += [fmt(row["value"], self.unit) for row in self.evidence_rows if _is_number(row.get("value"))]
        return values

    def sort_key(self):
        return (
            SEVERITY_ORDER.get(self.severity, 9),
            KIND_ORDER.get(self.kind, 9),
            self.date_expected or date.max,
            self.entity,
        )


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not (isinstance(value, float) and math.isnan(value))


def load_rules(app: str) -> list[Rule]:
    raw = yaml.safe_load((app_dir(app) / "rules.yaml").read_text(encoding="utf-8")) or {}
    rules = []
    for item in raw.get("rules", []):
        rules.append(
            Rule(
                id=item["id"],
                label=item["label"],
                metric=item["metric"],
                unit=item["unit"],
                op=item["op"],
                threshold=float(item["threshold"]),
                severity=item["severity"],
                owner=item["owner"],
                action=item["action"],
                thresholds={key: float(value) for key, value in (item.get("thresholds") or {}).items()},
                forecast_horizon_days=item.get("forecast_horizon_days"),
                entity_label=item.get("entity_label", ""),
            )
        )
    return rules


def _breached(value: float, threshold: float, op: str) -> bool:
    return value > threshold if op == ">" else value < threshold


def _evidence(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for record in frame.tail(6).to_dict("records"):
        clean = {}
        for key, value in record.items():
            if isinstance(value, pd.Timestamp):
                clean[key] = value.date().isoformat()
            elif isinstance(value, float):
                clean[key] = None if math.isnan(value) else round(value, 6)
            elif hasattr(value, "item"):
                clean[key] = value.item()
            else:
                clean[key] = value
        rows.append(clean)
    return rows


def evaluate(
    rules: list[Rule],
    source: DataSource,
    app: str,
    as_of: date,
    overrides: dict[str, float] | None = None,
) -> list[Flag]:
    overrides = overrides or {}
    flags: list[Flag] = []
    for rule in rules:
        frame = source.query(load_sql(app, rule.metric))
        if frame.empty:
            continue
        frame["period"] = pd.to_datetime(frame["period"])
        frame = frame[frame["period"] <= pd.Timestamp(as_of)].sort_values("period")
        for entity, group in frame.groupby("entity", sort=True):
            series = group.set_index("period")["value"].astype(float)
            valid = series.dropna()
            if valid.empty:
                continue
            entity = str(entity)
            threshold = rule.limit_for(entity, overrides)
            latest = float(valid.iloc[-1])
            latest_is_current = not math.isnan(float(series.iloc[-1]))
            common = dict(
                rule_id=rule.id, entity=entity, label=rule.label, unit=rule.unit, threshold=threshold,
                as_of=as_of, evidence_rows=_evidence(group[group["value"].notna()]), owner=rule.owner,
                action=rule.action, op=rule.op,
            )
            if latest_is_current and _breached(latest, threshold, rule.op):
                flags.append(Flag(id=f"{rule.id}:{entity}:now", kind="now", severity=rule.severity,
                                  actual=latest, projected=None, date_expected=None, **common))
                continue
            if not rule.forecast_horizon_days:
                continue
            projection = project(series, threshold, as_of, int(rule.forecast_horizon_days),
                                 direction="up" if rule.op == ">" else "down")
            if projection is None or projection.crossing_date is None:
                continue
            severity = "watch" if rule.severity == "watch" else "medium"
            flags.append(Flag(id=f"{rule.id}:{entity}:forecast", kind="forecast", severity=severity,
                              actual=latest, projected=projection.value_at_horizon,
                              date_expected=projection.crossing_date, **common))
    return sorted(flags, key=Flag.sort_key)
