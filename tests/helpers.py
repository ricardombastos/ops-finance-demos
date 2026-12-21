from datetime import date

from engine.rules import Flag

AS_OF = date(2026, 12, 14)


def evidence(values):
    months = ["2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"]
    return [{"period": m, "entity": "cyber", "value": v} for m, v in zip(months, values)]


def now_flag(**overrides) -> Flag:
    base = dict(
        id="loss_ratio:cyber:now", rule_id="loss_ratio", kind="now", severity="high", entity="cyber",
        label="Loss ratio", unit="pct", actual=0.70, threshold=0.65, projected=None, date_expected=None,
        as_of=AS_OF, evidence_rows=evidence([0.60, 0.62, 0.64, 0.66, 0.68, 0.70]), owner="@underwriting-lead",
        action="Review rate adequacy", op=">",
    )
    base.update(overrides)
    return Flag(**base)


def forecast_flag(**overrides) -> Flag:
    base = dict(
        id="loss_ratio:cyber:forecast", kind="forecast", severity="medium", actual=0.60, projected=0.688,
        date_expected=date(2027, 2, 14), evidence_rows=evidence([0.50, 0.52, 0.54, 0.56, 0.58, 0.60]),
    )
    base.update(overrides)
    return now_flag(**base)
