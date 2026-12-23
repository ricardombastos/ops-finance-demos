"""Charts drawn as part of the page: plain HTML and SVG, no plotting library.

Each function returns one finished card. The rules they share:
- The title is the takeaway in words. The drawing only backs it up.
- The plot is inset by the same amount on both sides, so it lines up with the headline and sits centered.
- No axis box, no grid. The few numbers that matter are written on the drawing; every point answers on hover.
- One thin ink line, no fill under it. Strong color is only for what needs attention. Dotted is always a projection.
- A limit is the zone it guards: a soft band with a thin solid edge and its name.
"""
from __future__ import annotations

from html import escape

import pandas as pd

from engine.rules import fmt, fmt_limit

ILLUSTRATIVE = "Illustrative data"
WORDS = {"now": "Past limit", "forecast": "At this rate", "ok": "Within limit"}
PLOT = 160  # px, the height of a full plot
MINI = 40
COLUMNS = 160


CSS = """
<style>
  .gc { --gc-inset: 28px; background: var(--fd-tile); border: 1px solid var(--fd-border); border-radius: var(--fd-card-radius);
    box-shadow: var(--fd-shadow); padding: 24px 0 20px; margin: 12px 0; container-type: inline-size; overflow: hidden; }
  .gc-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; padding: 0 var(--gc-inset) 18px; }
  .gc-title { font-family: var(--fd-heading); font-size: 16px; font-weight: var(--fd-heading-weight); letter-spacing: -.02em;
    line-height: 1.2; color: var(--fd-text); }
  .gc-sub { font-size: 12px; line-height: 1.5; color: var(--fd-muted); margin-top: 6px; }
  .gc-sub > span + span { margin-left: 6px; }
  .gc-value { font-family: var(--fd-heading); font-size: 26px; font-weight: var(--fd-heading-weight); letter-spacing: -.04em;
    line-height: 1; color: var(--fd-text); white-space: nowrap; }
  .gc-plot { position: relative; height: PLOTpx; margin: 0 var(--gc-inset); }
  .gc-plot svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
  .gc-path { fill: none; stroke: var(--fd-data); stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
  .gc-ahead { stroke: var(--fd-ahead); stroke-width: 1.75; stroke-dasharray: 0 6; stroke-linecap: round; vector-effect: non-scaling-stroke; }
  .gc-fill { position: absolute; inset: 0; background: color-mix(in srgb, var(--fd-accent) 9%, transparent); }
  .gc-past { position: absolute; inset: 0; }
  .gc-past .gc-fill { background: color-mix(in srgb, var(--fd-brick) 10%, transparent); }
  .gc-zero { position: absolute; left: 0; right: 0; border-top: 1px solid var(--fd-border-strong); }
  .gc-zero span { position: absolute; left: 0; bottom: 4px; font-size: 12px; color: var(--fd-muted); }
  .gc-zone { position: absolute; left: 0; right: 0; background: color-mix(in srgb, var(--fd-brick) 4%, transparent); border-radius: 4px 4px 0 0;
    border-bottom: 1px solid color-mix(in srgb, var(--fd-brick) 40%, transparent); }
  .gc-zone.below { border-radius: 0 0 6px 6px; border-bottom: 0; border-top: 1px solid color-mix(in srgb, var(--fd-brick) 40%, transparent); }
  .gc-zone span { position: absolute; left: 10px; bottom: 5px; font-size: 12px; font-weight: 500; color: var(--fd-brick); white-space: nowrap; }
  .gc-zone.below span { bottom: auto; top: 5px; }
  .gc-dot { position: absolute; width: 7px; height: 7px; margin: -3.5px 0 0 -3.5px; border-radius: 50%; background: var(--fd-data); }
  .gc-dot.now { background: var(--fd-brick); }
  .gc-dot.forecast { background: var(--fd-accent); }
  .gc-dot.land { box-sizing: border-box; background: var(--fd-tile); border: 2px solid var(--fd-ahead); }
  .gc-mark { position: absolute; transform: translate(-50%, -100%); margin-top: -12px; font-size: 13px; font-weight: 600;
    color: var(--fd-text); white-space: nowrap; }
  .gc-mark.under { transform: translate(-50%, 0); margin-top: 10px; } .gc-mark.under.end { transform: translate(-100%, 0); }
  .gc-mark.start { transform: translate(0, -100%); font-weight: 400; color: var(--fd-muted); margin-top: -8px; }
  .gc-mark.end { transform: translate(-100%, -100%); }
  .gc-months { position: relative; height: 18px; margin: 10px var(--gc-inset) 0; font-size: 12px; color: var(--fd-muted); }
  .gc-months span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  .gc-months span.first { transform: none; } .gc-months span.last { transform: translateX(-100%); }
  .gc-months span.land { color: var(--fd-accent-ink); font-weight: 600; }

  .gc-hit { position: absolute; top: 0; bottom: 0; z-index: 2; }
  .gc-tip { position: absolute; top: 0; bottom: 0; width: 0; border-left: 1px solid var(--fd-border-strong); opacity: 0;
    pointer-events: none; z-index: 3; transition: opacity 100ms ease; }
  .gc-hit:hover + .gc-tip { opacity: 1; }
  .gc-tip i { position: absolute; left: -.5px; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; background: var(--fd-text); }
  .gc-tip b { position: absolute; bottom: 6px; left: 8px; background: var(--fd-text); color: var(--fd-page); font-size: 12px; font-weight: 500;
    line-height: 1; padding: 7px 9px; border-radius: 6px; white-space: nowrap; }
  .gc-tip.flip b { left: auto; right: 8px; }

  .gc-key { flex-basis: 100%; display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12px; color: var(--fd-muted); margin-top: 8px; }
  .gc-key span { display: inline-flex; align-items: center; gap: 6px; }
  .gc-key i { width: 12px; height: 12px; border-radius: 3px; }

  /* Fill colors shared by bars, columns, blocks and their keys. */
  .gc-solid { background: var(--fd-accent); }
  .gc-soft { background: color-mix(in srgb, var(--fd-accent) 24%, var(--fd-tile)); }
  .gc-coming { background: color-mix(in srgb, var(--fd-accent) 10%, var(--fd-tile)); }
  .gc-brick { background: var(--fd-brick); }
  .gc-marked { background: var(--fd-hover); box-shadow: inset 0 0 0 1px var(--fd-border-strong); }

  .gc-meters { padding: 0 var(--gc-inset); }
  .gc-meter { display: grid; grid-template-columns: 160px minmax(0, 1fr) 112px; align-items: center; gap: 14px; padding: 9px 0; font-size: 13px; }
  .gc-meter .name { color: var(--fd-text); font-weight: 500; }
  .gc-meter .track { height: 6px; border-radius: 3px 0 0 3px; background: color-mix(in srgb, var(--fd-accent) 9%, var(--fd-tile));
    border-right: 1.5px solid color-mix(in srgb, var(--fd-brick) 40%, transparent); box-sizing: border-box; }
  .gc-meter .fill { height: 100%; border-radius: 4px 0 0 4px; }
  .gc-meter .value { text-align: right; font-weight: 600; color: var(--fd-text); white-space: nowrap; }
  .gc-meter .value span { color: var(--fd-faint); font-size: 12px; font-weight: 400; }
  .gc-meter .name .fd-icon { margin-left: 6px; }

  .gc-cols { position: relative; display: grid; grid-template-rows: minmax(0, 1fr); grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); height: COLSpx; margin: 0 var(--gc-inset); }
  .gc-col { position: relative; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; z-index: 1; }
  .gc-col .stack { width: min(28px, 50%); display: flex; flex-direction: column; justify-content: flex-end; gap: 2px; }
  .gc-col .stack div:first-child { border-radius: 4px 4px 0 0; }
  .gc-col .total { font-size: 13px; font-weight: 600; color: var(--fd-text); margin-bottom: 5px; }
  .gc-line { position: absolute; left: 0; right: 0; border-top: 1px solid var(--fd-brick); z-index: 2; }
  .gc-names { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); margin: 10px var(--gc-inset) 0; font-size: 12px;
    color: var(--fd-muted); text-align: center; border: 0; }
  .gc-names .on { color: var(--fd-text); font-weight: 600; }
  .gc-blocks { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); align-items: end; min-height: 60px; margin: 0 var(--gc-inset); }
  .gc-pile { display: flex; flex-direction: column; align-items: center; gap: 4px; }
  .gc-block { width: min(28px, 50%); height: 10px; border-radius: 3px; }
  .gc-block.now { background: var(--fd-brick); } .gc-block.forecast { background: var(--fd-accent); }
  .gc-block.none { height: 4px; border-radius: 2px; background: var(--fd-border); }

  .gc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; margin: 12px 0; }
  .gc-foot { color: var(--fd-faint); font-size: 12px; margin: -4px 0 4px; }
  .gc-grid .gc { --gc-inset: 20px; margin: 0; padding: 18px 0 0; }
  .gc-grid .gc-head { display: block; padding-bottom: 12px; }
  .gc-grid .gc-title { font-size: 13px; letter-spacing: -.01em; color: var(--fd-muted); }
  .gc-grid .gc-value { margin-top: 6px; }
  .gc-grid .gc-plot { height: MINIpx; margin: 0; }


  @container (max-width: 560px) {
    .gc-months span.opt { display: none; }
    .gc-meter { grid-template-columns: minmax(0, 1fr) auto; gap: 6px 8px; }
    .gc-meter .track-cell { grid-column: 1 / -1; grid-row: 2; }
    .gc-names, .gc-col .total { font-size: 11px; }
  }
  @media (max-width: 720px) { .gc { --gc-inset: 18px; } }
</style>
""".replace("PLOTpx", f"{PLOT}px").replace("MINIpx", f"{MINI}px").replace("COLSpx", f"{COLUMNS}px")


# ---------- geometry ----------

def domain(values: list[float], limit: float | None, breach: str = "above", band: float = 0.16) -> tuple[float, float]:
    """The lowest and highest value drawn, with room for the limit band and its name."""
    seen = list(values) + ([limit] if limit is not None else [])
    low, high = min(seen), max(seen)
    span = (high - low) or abs(high) or 1.0
    low, high = low - 0.12 * span, high + 0.14 * span
    if limit is not None and breach == "above":
        high = max(high, (limit - band * low) / (1 - band))
    elif limit is not None:
        low = min(low, (limit - band * high) / (1 - band))
    return low, high


def sample_curve(points: list[tuple[float, float]], steps: int = 10) -> list[tuple[float, float]]:
    """A smooth line through the points that never rises or falls past them (monotone cubic)."""
    if len(points) < 3:
        return list(points)
    gaps = [(b[0] - a[0]) or 1e-9 for a, b in zip(points, points[1:])]
    slopes = [(b[1] - a[1]) / gap for (a, b), gap in zip(zip(points, points[1:]), gaps)]
    tangents = [slopes[0]]
    for before, after in zip(slopes, slopes[1:]):
        tangents.append(0.0 if before * after <= 0 else 2 * before * after / (before + after))
    tangents.append(slopes[-1])
    curve = [points[0]]
    for index, gap in enumerate(gaps):
        (x0, y0), (_, y1) = points[index], points[index + 1]
        m0, m1 = tangents[index] * gap, tangents[index + 1] * gap
        for step in range(1, steps + 1):
            t = step / steps
            y = ((2 * t**3 - 3 * t**2 + 1) * y0 + (t**3 - 2 * t**2 + t) * m0
                 + (-2 * t**3 + 3 * t**2) * y1 + (t**3 - t**2) * m1)
            curve.append((x0 + gap * t, min(max(y, min(y0, y1)), max(y0, y1))))
    curve[-1] = points[-1]
    return curve


def month_labels(days, most: int = 6) -> list[tuple[pd.Timestamp, str]]:
    """Labels on the data points, named for the month each one measures. The year shows first and when it changes."""
    days = sorted({pd.Timestamp(day) for day in days})
    stride = max(1, -(-len(days) // most))
    picked = days[::-1][::stride][::-1]
    return [(day, f"{day:%b %Y}" if index == 0 or day.year != picked[index - 1].year else f"{day:%b}")
            for index, day in enumerate(picked)]


def _d(points) -> str:
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in points)


def _polygon(points, floor: float = 100.0) -> str:
    edge = [*points, (points[-1][0], floor), (points[0][0], floor)]
    return "polygon(" + ", ".join(f"{x:.2f}% {y:.2f}%" for x, y in edge) + ")"


def _fill(curve) -> str:
    return f'<div class="gc-fill" style="clip-path:{_polygon(curve)}"></div>'


def _tips(xy, texts) -> str:
    """One invisible column per point; hovering it shows that point's reading."""
    out = []
    for index, ((x, y), text) in enumerate(zip(xy, texts)):
        left = 0.0 if index == 0 else (xy[index - 1][0] + x) / 2
        right = 100.0 if index == len(xy) - 1 else (xy[index + 1][0] + x) / 2
        flip = " flip" if x > 60 else ""
        out.append(f'<div class="gc-hit" style="left:{left:.2f}%;width:{right - left:.2f}%"></div>'
                   f'<div class="gc-tip{flip}" style="left:{x:.2f}%"><i style="top:{y:.2f}%"></i><b>{escape(text)}</b></div>')
    return "".join(out)


def _labels(items: list[tuple[float, str, str]]) -> str:
    """items: (x percent, text, extra class). Labels at the edges align to the edge instead of hanging over it."""
    out = []
    for index, (x, text, extra) in enumerate(items):
        side = "first" if x < 4 else "last" if x > 96 else ""
        if 0 < index < len(items) - 1 and (len(items) - 1 - index) % 2:
            extra = f"{extra} opt"
        out.append(f'<span class="{" ".join(f"{side} {extra}".split())}" style="left:{x:.2f}%">{escape(text)}</span>')
    return f'<div class="gc-months">{"".join(out)}</div>'


def _head(title: str, sub: str) -> str:
    return (f'<div class="gc-head"><div><div class="gc-title">{escape(title)}</div>'
            f'<div class="gc-sub">{sub}</div></div></div>')


def _moved(first: float, last: float) -> str:
    return "up from" if last > first else "down from" if last < first else "the same as"


def _icon(kind: str, op: str = ">") -> str:
    from engine import ui  # ui loads this module's CSS, so the icon is fetched late
    return f'<span title="{WORDS[kind]}">{ui.status_icon(kind, op)}</span>'


def _key(items: list[tuple[str, str]]) -> str:
    return '<div class="gc-key">' + "".join(f'<span><i class="{fill}"></i>{escape(text)}</span>' for fill, text in items) + "</div>"


# ---------- cards ----------

def trend_card(title: str, points: list[tuple], unit: str, limit: float | None = None, breach: str = "above",
               status: str | None = None, landing=None, takeaway: str = "") -> str:
    """One series over time, against its limit when it has one. The title says where it stands."""
    points = [(pd.Timestamp(day), float(value)) for day, value in points]
    values = [value for _, value in points]
    start, last = points[0][0], points[-1][0]
    end = pd.Timestamp(landing) if landing else last
    length = max((end - start).total_seconds(), 1.0)
    low, high = domain(values, limit, breach)

    def x(day) -> float:
        return (day - start).total_seconds() / length * 100

    def y(value: float) -> float:
        return (high - value) / (high - low) * 100

    xy = [(x(day), y(value)) for day, value in points]
    curve = sample_curve(xy)
    parts, svg = [], f'<path class="gc-path" d="{_d(curve)}"/>'
    if limit is not None:
        edge = y(limit)
        place = f"top:0;height:{edge:.2f}%" if breach == "above" else f"top:{edge:.2f}%;bottom:0"
        name = f"{'Limit' if breach == 'above' else 'Floor'} {fmt(limit, unit)}"
        parts.append(f'<div class="gc-zone{"" if breach == "above" else " below"}" style="{place}"><span>{escape(name)}</span></div>')
    if limit is not None and status == "now" and breach == "above":
        parts.append(f'<div class="gc-past" style="clip-path:inset(0 0 {100 - y(limit):.2f}% 0)">{_fill(curve)}</div>')
    if landing and limit is not None:
        svg += f'<line class="gc-ahead" x1="{xy[-1][0]:.2f}" y1="{xy[-1][1]:.2f}" x2="100" y2="{y(limit):.2f}"/>'
    parts.append(f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{svg}</svg>')
    if landing and limit is not None:
        parts.append(f'<div class="gc-dot land" style="left:100%;top:{y(limit):.2f}%"></div>')
    tone = status if status in ("now", "forecast") else ""
    parts.append(f'<div class="gc-dot {tone}" style="left:{xy[-1][0]:.2f}%;top:{xy[-1][1]:.2f}%"></div>')
    side = " end" if xy[-1][0] > 94 else ""
    if limit is not None and breach == "above" and 0 <= (xy[-1][1] - y(limit)) / 100 * PLOT < 34:
        side = " under" + side  # above the point it would sit on the limit line
    parts.append(f'<div class="gc-mark{side}" style="left:{xy[-1][0]:.2f}%;top:{xy[-1][1]:.2f}%">{escape(fmt(values[-1], unit))}</div>')
    hidden = limit is not None and breach == "above" and -4 <= (xy[0][1] - y(limit)) / 100 * PLOT < 26
    if not hidden:  # just under the limit line it would sit on the limit's name; the subtitle gives the same number
        parts.append(f'<div class="gc-mark start" style="left:0;top:{xy[0][1]:.2f}%">{escape(fmt(values[0], unit))}</div>')
    parts.append(_tips(xy, [f"{day:%b %Y}  {fmt(value, unit)}" for day, value in points]))

    labels = []
    for day, text in month_labels([day for day, _ in points]):
        if not labels or x(day) - labels[-1][0] >= 12:  # a label that would touch the one before is left out
            labels.append((x(day), text, ""))
    if landing:
        labels = [item for item in labels if item[0] < 90] + [(100.0, f"{end:%b} {end.day}", "land")]
    word = "limit" if breach == "above" else "floor"
    if takeaway:
        heading = takeaway
    elif limit is None:
        heading = title
    elif landing:
        heading = f"{title} reaches its {fmt_limit(limit, unit)} {word} around {end:%b} {end.day}"
    elif status == "now":
        heading = f"{title} is past its {fmt_limit(limit, unit)} {word}"
    else:
        heading = f"{title} is {'under' if breach == 'above' else 'above'} its {fmt_limit(limit, unit)} {word}"
    change = f"{fmt(values[-1], unit)} now, {_moved(values[0], values[-1])} {fmt(values[0], unit)} in {start:%b %Y}"
    icon = _icon(status, ">" if breach == "above" else "<") if status else ""
    sub = f"{icon}<span>{escape(change)}</span><span>·</span><span>{ILLUSTRATIVE}</span>"
    return (f'<div class="gc">{_head(heading, sub)}'
            f'<div class="gc-plot" role="img" aria-label="{escape(heading)}. {escape(change)}">{"".join(parts)}</div>{_labels(labels)}</div>')


def mini_card(title: str, points: list[tuple], unit: str) -> str:
    """A number with its trend running along the bottom of the card."""
    values = [float(value) for _, value in points]
    low, high = min(values), max(values)
    # A series that barely moves is drawn as a nearly flat line, so noise never looks like a trend.
    span = max(high - low, 0.2 * max(abs(low), abs(high))) or 1.0
    high += (span - (high - low)) / 2
    step = 100 / max(len(values) - 1, 1)
    xy = [(index * step, 12 + (high - value) / span * 66) for index, value in enumerate(values)]
    curve = sample_curve(xy, 6)
    days = [pd.Timestamp(day) for day, _ in points]
    if fmt(values[0], unit) == fmt(values[-1], unit):
        change = "Same as"
    elif unit == "pct":
        change = f"{(values[-1] - values[0]) * 100:+.1f} pts since"
    elif unit == "count" or values[0] <= 0 or values[-1] / values[0] > 4:
        change = f"{_moved(values[0], values[-1])} {fmt(values[0], unit)} in"  # from a tiny start a percentage says nothing
    else:
        change = f"{(values[-1] / values[0] - 1) * 100:+.0f}% since"
    return (f'<div class="gc"><div class="gc-head"><div class="gc-title">{escape(title)}</div>'
            f'<div class="gc-value">{escape(fmt(values[-1], unit))}</div>'
            f'<div class="gc-sub">{change} {days[0]:%b %Y}</div></div>'
            f'<div class="gc-plot" role="img" aria-label="{escape(title)}, {change} {days[0]:%B %Y}">'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path class="gc-path" d="{_d(curve)}"/></svg>'
            f'{_tips(xy, [f"{day:%b %Y}  {fmt(value, unit)}" for day, value in zip(days, values)])}</div></div>')


def mini_grid(cards: list[str]) -> str:
    return f'<div class="gc-grid">{"".join(cards)}</div><div class="gc-foot">{ILLUSTRATIVE}</div>'


def _bare(value: float, unit: str) -> str:
    """The value without a unit word, for places where the unit follows right after."""
    return fmt(value, unit).split(" ")[0]


def meter_card(title: str, rows: list[dict], unit: str, measure: str = "Share of each limit used") -> str:
    """How much of its own limit each item has used, closest first. Every bar runs toward the same edge."""
    rows = sorted(rows, key=lambda row: row["value"] / row["limit"], reverse=True)
    fills = {"now": "gc-brick", "forecast": "gc-solid", "ok": "gc-soft"}
    body = []
    for row in rows:
        icon = "" if row["status"] == "ok" else _icon(row["status"])
        body.append(
            f'<div class="gc-meter"><div class="name">{escape(row["name"])}{icon}</div>'
            f'<div class="track-cell"><div class="track">'
            f'<div class="fill {fills[row["status"]]}" style="width:{min(row["value"] / row["limit"], 1) * 100:.1f}%"></div></div></div>'
            f'<div class="value">{escape(_bare(row["value"], unit))} <span>of {escape(fmt(row["limit"], unit))}</span></div></div>')
    sub = f"<span>{escape(measure)}</span><span>·</span><span>{ILLUSTRATIVE}</span>"
    return f'<div class="gc">{_head(title, sub)}<div class="gc-meters">{"".join(body)}</div></div>'


def columns_card(title: str, rows: list[tuple[str, float, float]], unit: str, limit: float, names: tuple[str, str],
                 limit_name: str = "Limit", total_word: str = "expected", rest: str = "gc-coming") -> str:
    """rows: (label, known so far, expected total). The rest, between the two, is drawn in the `rest` fill."""
    top = max([limit, *(max(known, total) for _, known, total in rows)]) * 1.2  # room for the number above the tallest bar
    cols = []
    for label, known, total in rows:
        coming = max(total - known, 0.0)
        tip = f"{label}: {fmt(known, unit)} {names[0].lower()}, {fmt(total, unit)} {total_word}"
        parts = f'<div class="{rest}" style="height:{coming / top * COLUMNS:.0f}px"></div>' if coming / top > 0.004 else ""
        parts += f'<div class="gc-soft" style="height:{known / top * COLUMNS:.0f}px"></div>'
        cols.append(f'<div class="gc-col" title="{escape(tip)}"><div class="total">{total * 100:.0f}%</div><div class="stack">{parts}</div></div>'
                    if unit == "pct" else
                    f'<div class="gc-col" title="{escape(tip)}"><div class="total">{escape(fmt(total, unit))}</div><div class="stack">{parts}</div></div>')
    key = _key([("gc-soft", names[0]), (rest, names[1]), ("gc-brick", f"{limit_name} {fmt(limit, unit)}")])
    labels = "".join(f"<div>{escape(label)}</div>" for label, _, _ in rows)
    return (f'<div class="gc">{_head(title, f"<span>{ILLUSTRATIVE}</span>" + key)}'
            f'<div class="gc-cols" role="img" aria-label="{escape(title)}"><div class="gc-line" style="bottom:{limit / top * 100:.2f}%"></div>'
            f'{"".join(cols)}</div><div class="gc-names">{labels}</div></div>')


def blocks_card(title: str, rows: list[tuple[str, int, int]]) -> str:
    """rows: (label, past limit, at this rate). One block is one flag, so the count can be read by eye."""
    piles = []
    for label, now, ahead in rows:
        blocks = '<div class="gc-block forecast"></div>' * ahead + '<div class="gc-block now"></div>' * now
        piles.append(f'<div class="gc-pile" title="{escape(label)}: {now} past limit, {ahead} at this rate">'
                     f'{blocks or """<div class="gc-block none"></div>"""}</div>')
    key = _key([("gc-brick", WORDS["now"]), ("gc-solid", WORDS["forecast"])])
    names = "".join(f'<div class="{"on" if index == len(rows) - 1 else ""}">{escape(label)}</div>'
                    for index, (label, _, _) in enumerate(rows))
    return (f'<div class="gc">{_head(title, f"<span>One block is one flag</span><span>·</span><span>{ILLUSTRATIVE}</span>" + key)}'
            f'<div class="gc-blocks">{"".join(piles)}</div><div class="gc-names">{names}</div></div>')


def payback_card(points: list[tuple[int, float]], payback: int | None) -> str:
    """A running total that starts below zero, and the month it gets back to it."""
    values = [float(value) for _, value in points]
    low, high = min(values + [0.0]), max(values + [0.0])
    span = (high - low) or 1.0
    low, high = low - 0.1 * span, high + 0.16 * span
    first, last = points[0][0], points[-1][0]

    def x(month) -> float:
        return (month - first) / max(last - first, 1) * 100

    def y(value: float) -> float:
        return (high - value) / (high - low) * 100

    xy = [(x(month), y(value)) for (month, _), value in zip(points, values)]
    zero = y(0.0)
    parts = [f'<div class="gc-zero" style="top:{zero:.2f}%"><span>Break-even</span></div>',
             f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path class="gc-path" d="{_d(xy)}"/></svg>']
    if payback:
        parts.append(f'<div class="gc-dot forecast" style="left:{x(payback):.2f}%;top:{zero:.2f}%"></div>')
    parts.append(f'<div class="gc-mark end" style="left:100%;top:{xy[-1][1]:.2f}%">{escape(fmt(values[-1], "usd"))}</div>')
    parts.append(_tips(xy, [f"Month {month}  {fmt(value, 'usd')}" for (month, _), value in zip(points, values)]))
    marks = [first] + [month for month in (12, 24) if first < month < last] + [last]
    labels = _labels([(x(month), f"Month {month}", "") for month in marks]).replace(" opt", "").replace('"opt"', '""')
    heading = f"Pays back in month {payback}" if payback else f"Does not pay back in {last} months"
    return (f'<div class="gc">{_head(heading, f"<span>Cumulative result</span><span>·</span><span>{ILLUSTRATIVE}</span>")}'
            f'<div class="gc-plot" role="img" aria-label="{escape(heading)}">{"".join(parts)}</div>{labels}</div>')
