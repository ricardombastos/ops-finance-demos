"""The bridge between a demo and the BI kit in kit/.

Python works out every number and hands over one plain model. The kit (React, built into engine/bi_dist)
only draws it: pages are lists of typed blocks, and any block can be reused by any demo.

    from engine.bi import run_board
    run_board("pika", board.build)      # build(ctx) returns the facts, the measures and the pages
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml
from PIL import Image, ImageDraw

from engine import monitor, shell
from engine.config import app_dir, repo_root
from engine.cycle import CycleResult
from engine.explain import explain
from engine.rules import Flag, Rule, evaluate, limit_word
from engine.schemes import complete, contrast, glass, mix, parse, to_hex
from engine.shell import Ctx, SavedSample
from engine.slack import build_payload
from engine.sources import CsvUpload, SchemaError, list_sql

KIT_SOURCE = repo_root() / "kit"
KIT_JS = repo_root() / "engine" / "bi_dist" / "kit.js"
KIT_CSS = repo_root() / "engine" / "bi_dist" / "kit.css"
KIT_STAMP = repo_root() / "engine" / "bi_dist" / "stamp.txt"

# kind -> what it draws. The kit has one component per name (kit/src/blocks/index.ts); a test keeps the two in step.
BLOCKS = {
    "hero": "the answer in one line over the company's scene, with the key figures",
    "rank": "one measure by entity, sorted, with a switch between two ways of counting",
    "attention": "what is past a limit or heading there",
    "flow": "the steps behind one cost, drawn as a pipe that narrows where it got worse",
    "explore": "every tracked series in a list, and the picked one drawn large",
    "whatif": "inputs that look up an answer worked out ahead of time",
    "bubble": "two measures against each other, with a third as the size of the circle",
    "pie": "how one total splits up, and a second total beside it",
    "table": "a few rows of figures and a total, with the last column to look at",
    "bridge": "one amount walked to another, with every difference named",
    "worklist": "documents to act on, the sums behind each call, and a note to copy",
    "abtest": "whether an A/B result is strong enough to act on",
    "runs": "past runs, and a button that runs the rules again",
    "stream": "one run drawn from the data through the rules to the alerts, with past runs to step through",
    "thread": "the Slack channel as the team would see it",
    "sources": "what the demo is based on, with links",
    "code": "the SQL behind each number",
}
# What a block cannot be drawn without. kit/README.md explains each option.
NEEDS = {
    "hero": ("measure", "measures", "headline", "board"),
    "rank": ("measure", "title"),
    "flow": ("steps", "splits", "advice", "result"),
    "whatif": ("axes", "cells", "calls", "chart", "figures", "method"),
    "bubble": ("x", "y", "size", "title"),
    "pie": ("measure", "title"),
    "table": ("title", "columns", "rows", "unit"),
    "bridge": ("title", "steps", "unit"),
    "worklist": ("title", "items", "unit"),
    "abtest": ("presets", "version_label"),
}
# What it can do without. An option in neither list is refused: the kit would ignore it and say nothing.
MAY = {"hero": ("go", "line"), "rank": ("draw", "ghost", "rule"), "flow": ("note",), "whatif": ("empty", "month", "range_label", "why"),
       "pie": ("against",), "table": ("go", "sub"), "bridge": ("note", "sub"), "worklist": ("download", "empty", "note_title", "open", "sub", "summary", "trail_title")}
SPANS = (4, 5, 7, 8, 12)  # of 12
# What the entries inside an option have to carry.
AXIS, FIGURE, CALL = ("id", "label", "control", "options", "default"), ("label", "unit"), ("name", "tone", "text")
STEP, SPLIT = ("id", "label", "detail", "icon", "unit"), ("since", "before", "after", "cause", "steps")
PRESET = ("name", "a", "b", "rate_a", "rate_b")
ITEM, SUM = ("name", "detail", "value", "tone", "status", "facts", "why"), ("label", "value", "unit")
CONTROLS, TONES = ("choice", "slider"), ("go", "wait", "stop")
ICONS = set("alert arrow budget book agent check next clock copy data download test hash home info chart moon click pause page "
            "play search limits sun table tag upload product close".split())  # the names in kit/src/icons.tsx
UNITS = ("pct", "ratio", "usd", "price", "count", "rate", "days", "weeks")  # kit/README.md shows one of each
DRAWS = ("bars", "dots")
MEASURED = {"bubble": ("x", "y", "size"), "pie": ("measure", "against")}  # the options that name a measure, where it is not only `measure`
CORNERS = ("round", "square")
INKS = {"light": "#ffffff", "dark": "#000000"}
SCALES = ("steps", "value")  # how a what-if chart spaces its options
MAX_UPLOAD = 6_000_000  # characters, all files together
REPLAY = 8


def takes(kind: str) -> set[str]:
    return {*NEEDS.get(kind, ()), *MAY.get(kind, ())}


def block(kind: str, span: int = 12, **props) -> dict:
    if kind not in BLOCKS:
        raise ValueError(f"Unknown block '{kind}'. The kit has: {', '.join(BLOCKS)}")
    where = f"The '{kind}' block"
    if span not in SPANS:
        raise ValueError(f"{where} cannot be {span} wide. It can be: {', '.join(map(str, SPANS))}")
    if missing := [name for name in NEEDS.get(kind, ()) if name not in props]:
        raise ValueError(f"{where} needs: {', '.join(missing)}. See kit/README.md")
    if extra := sorted(set(props) - takes(kind)):
        raise ValueError(f"{where} has no option '{extra[0]}'. It takes {', '.join(sorted(takes(kind))) or 'none'}")
    if kind == "hero":
        _entries(f"{where}: `board`", [props["board"]], ("label",))
        if "go" in props:
            _entries(f"{where}: `go`", [props["go"]], ("page", "label"))
    if kind == "abtest":
        _entries(f"{where}: `presets`", props["presets"], PRESET)
    if kind == "flow":
        _check_flow(where, props)
    if kind == "whatif":
        _check_answers(where, props)
    if kind == "table":
        _check_table(where, props)
    if kind == "bridge":
        _check_bridge(where, props)
    if kind == "worklist":
        _check_worklist(where, props)
    return {"kind": kind, "span": span, **props}


def _entries(what: str, items: list[dict], names: tuple[str, ...]) -> None:
    if not items:
        raise ValueError(f"{what} is empty")
    for index, item in enumerate(items):
        if missing := [name for name in names if name not in item]:
            raise ValueError(f"{what}, entry {index}, needs: {', '.join(missing)}")


def _one_of(what: str, name: str, value: str, known) -> None:
    if value not in known:
        raise ValueError(f"{what} has the {name} '{value}'. The kit has: {', '.join(known)}")


def _check_flow(where: str, props: dict) -> None:
    """Every step needs its advice, and every split a then and a now for every step."""
    _entries(f"{where}: `steps`", props["steps"], STEP)
    names = [step["id"] for step in props["steps"]]
    for step in props["steps"]:
        _one_of(f"{where}: step '{step['id']}'", "unit", step["unit"], UNITS)
        _one_of(f"{where}: step '{step['id']}'", "icon", step["icon"], sorted(ICONS))
    if missing := [name for name in names if name not in props["advice"]]:
        raise ValueError(f"{where}: `advice` needs an entry for: {', '.join(missing)}")
    for entity, months in props["splits"].items():
        for month, split in months.items():
            if missing := [name for name in SPLIT if name not in split] or [name for name in names if name not in split["steps"]]:
                raise ValueError(f"{where}: `splits`, {entity} in {month}, needs: {', '.join(missing)}")


def _check_answers(where: str, props: dict) -> None:
    """The table of a what-if: one cell per combination of its axes, in order, the last axis moving fastest."""
    axes, cells, calls = props["axes"], props["cells"], props["calls"]
    _entries(f"{where}: `axes`", axes, AXIS)
    _entries(f"{where}: `figures`", props["figures"], FIGURE)
    _entries(f"{where}: `calls`", calls, CALL)
    for axis in axes:
        _one_of(f"{where}: axis '{axis['id']}'", "control", axis["control"], CONTROLS)
        if axis["default"] not in range(len(axis["options"])):
            raise ValueError(f"{where}: axis '{axis['id']}' has {len(axis['options'])} options, so its default cannot be {axis['default']}. It is a place in the list, from 0")
    for figure in props["figures"]:
        _one_of(f"{where}: figure '{figure['label']}'", "unit", figure["unit"], UNITS)
    for call in calls:
        _one_of(f"{where}: call '{call['name']}'", "tone", call["tone"], TONES)
    if not isinstance(props["method"], list):
        raise ValueError(f"{where}: `method` is a list of lines")
    known = [axis["id"] for axis in axes]
    if props["chart"]["x"] not in known:
        raise ValueError(f"{where} draws axis '{props['chart']['x']}', but its axes are: {', '.join(known)}")
    if not isinstance(props["chart"].get("limit", 0), (int, float)):
        raise ValueError(f"{where}: the `limit` of `chart` is a number, in the unit of the first figure")
    _one_of(f"{where}: `chart`", "scale", scale := props["chart"].get("scale", "steps"), SCALES)
    along = [option["value"] for option in axes[known.index(props["chart"]["x"])]["options"]]
    if scale == "value" and not (all(isinstance(value, (int, float)) for value in along) and along == sorted(set(along))):
        raise ValueError(f"{where}: to space axis '{props['chart']['x']}' by value, its options have to be numbers that rise")
    need, wide = math.prod(len(axis["options"]) for axis in axes), 3 + len(props["figures"])
    if len(cells) != need:
        raise ValueError(f"{where} has {len(cells)} cells, and its axes make {need} combinations")
    for index, cell in enumerate(cells):
        if cell is None:
            continue
        if len(cell) != wide:
            raise ValueError(f"{where}: cell {index} has {len(cell)} values. It needs value, low, high, call and one more for each figure after the first")
        if cell[3] not in range(len(calls)):
            raise ValueError(f"{where}: cell {index} asks for call {cell[3]}, and there are {len(calls)}")


def _check_table(where: str, props: dict) -> None:
    """The first column is the name, so each row has one figure for every column after it."""
    _one_of(where, "unit", props["unit"], UNITS)
    _entries(f"{where}: `rows`", props["rows"], ("name", "status", "tone", "values"))
    if "go" in props:
        _entries(f"{where}: `go`", [props["go"]], ("page", "label"))
    for row in props["rows"]:
        _one_of(f"{where}: row '{row['name']}'", "tone", row["tone"], TONES)
        if len(row["values"]) != len(props["columns"]) - 1:
            raise ValueError(f"{where}: row '{row['name']}' has {len(row['values'])} figures for {len(props['columns']) - 1} columns after the name")


def _check_bridge(where: str, props: dict) -> None:
    """Starts and ends on a total, and every total is what the steps before it add up to."""
    steps = props["steps"]
    _one_of(where, "unit", props["unit"], UNITS)
    _entries(f"{where}: `steps`", steps, ("label", "value"))
    if not (steps[0].get("total") and steps[-1].get("total")):
        raise ValueError(f"{where}: the first and the last of `steps` need `total`")
    running = steps[0]["value"]
    for step in steps[1:]:
        if "tone" in step:
            _one_of(f"{where}: step '{step['label']}'", "tone", step["tone"], TONES)
        if not step.get("total"):
            running += step["value"]
        elif abs(running - step["value"]) > 0.01:
            raise ValueError(f"{where}: the steps before '{step['label']}' add up to {running:,.2f}, not {step['value']:,.2f}")


def _check_worklist(where: str, props: dict) -> None:
    """An empty list is fine: there is nothing to do."""
    _one_of(where, "unit", props["unit"], UNITS)
    if props["items"]:
        _entries(f"{where}: `items`", props["items"], ITEM)
        if props.get("open", 0) not in range(len(props["items"])):
            raise ValueError(f"{where} opens row {props['open']}, and it has {len(props['items'])}. `open` is a place in the list, from 0")
    if "download" in props:
        _entries(f"{where}: `download`", [props["download"]], ("label", "name", "text"))
    figures = [(f"{where}: `summary`", props["summary"])] if "summary" in props else []
    for item in props["items"]:
        _one_of(f"{where}: item '{item['name']}'", "tone", item["tone"], TONES)
        figures.append((f"{where}: item '{item['name']}': `facts`", item["facts"]))
        for row in item.get("trail", []):
            _entries(f"{where}: item '{item['name']}': `trail`", [row], ("name", "detail", "tone", "steps"))
            figures.append((f"{where}: item '{item['name']}': `trail`", row["steps"]))
    for what, lines in figures:
        _entries(what, lines, SUM)
        for line in lines:
            _one_of(f"{what}: '{line['label']}'", "unit", line["unit"], UNITS)


def _check_title(where: str, title: dict, readings: list[str], months: list[str]) -> None:
    """`same`, or one for each reading or each month. No page may come up without a title, or with one it never shows."""
    if "same" not in title and not set(readings) <= set(title) and not (months and set(months) <= set(title)):
        raise ValueError(f"{where}: `title` needs `same`, or an entry for every reading ({', '.join(readings)}) or month")
    if months and (unknown := [name for name in title if name not in ("same", *readings, *months)]):
        raise ValueError(f"{where}: `title` has words for {unknown[0]}. The months are: {', '.join(months)}")


def check_board(board: dict, rules: set[str], per_entity: set[str] = frozenset()) -> None:
    """Name a mistake here. In the browser it would only be an empty page. per_entity: the rules that use `thresholds`."""
    readings = [reading["id"] for reading in board["readings"]]
    measures = {item["id"]: item for item in board["measures"]}
    fields = set(board["facts"][0]) if board["facts"] else None

    def every_reading(what: str, given: dict, extra: tuple[str, ...] = (), readings: list[str] = readings) -> None:
        missing = [name for name in (*extra, *readings) if name not in given]
        if missing:
            raise ValueError(f"{what} needs an entry for: {', '.join(missing)}")

    for item in board["measures"]:
        if item["unit"] not in UNITS:
            raise ValueError(f"Measure '{item['id']}' has the unit '{item['unit']}'. The kit draws: {', '.join(UNITS)}")
        for part in ("num", "den"):
            if part in item:
                every_reading(f"Measure '{item['id']}': `{part}`", item[part])
                for field in item[part].values():
                    if fields is not None and field not in fields:
                        raise ValueError(f"Measure '{item['id']}' adds up '{field}', which is not in the facts")
    months = sorted({row["month"] for row in board["facts"]})
    if board.get("focus"):
        _one_of("The board's `focus`", "entity", board["focus"], board["entities"])
    for page in board["pages"]:
        for item in page["blocks"]:
            where = f"The '{item['kind']}' block"
            drawn = [item[key] for key in MEASURED.get(item["kind"], ("measure",)) if key in item]
            for name in drawn + list(item.get("measures", [])):
                if name not in measures:
                    raise ValueError(f"{where} asks for the measure '{name}'. The board has: {', '.join(measures)}")
            if item.get("rule") and item["rule"] not in rules:
                raise ValueError(f"{where} asks for the rule '{item['rule']}'. rules.yaml has: {', '.join(sorted(rules))}")
            if item["kind"] == "hero":
                every_reading(f"{where}: `headline`", item["headline"])
                if months and (unknown := [month for month in item.get("line", {}) if month not in months]):
                    raise ValueError(f"{where}: `line` has words for {unknown[0]}. The months are: {', '.join(months)}")
            if item.get("go") and item["go"]["page"] not in [each["key"] for each in board["pages"]]:
                raise ValueError(f"{where} opens the page '{item['go']['page']}', which the board does not have")
            if item["kind"] in ("bubble", "pie"):
                _check_title(where, item["title"], readings, months)
            if item["kind"] == "pie" and (rates := [name for name in drawn if "den" in measures[name]]):
                raise ValueError(f"{where}: '{rates[0]}' is a rate, and a pie shows the parts of a whole. Use a measure without `den`")
            if item["kind"] == "rank":
                if item.get("draw", "bars") not in DRAWS:
                    raise ValueError(f"{where}: `draw` is one of: {', '.join(DRAWS)}")
                if item.get("rule") in per_entity:
                    raise ValueError(f"{where} shades one limit, and '{item['rule']}' has a limit per entity. Here, leave out `rule`")
                drawn = measures[item["measure"]]
                one_way = all(len({drawn[part][name] for name in readings}) == 1 for part in ("num", "den") if part in drawn)
                every_reading(f"{where}: `title`", item["title"], ("same",), readings=[] if one_way else readings)


def board_page(key: str, title: str, icon: str, *blocks: dict | None) -> dict:
    """icon: one of ICONS."""
    if icon not in ICONS:
        raise ValueError(f"Unknown icon '{icon}'. The kit has: {', '.join(sorted(ICONS))}")
    return {"key": key, "title": title, "icon": icon, "blocks": [item for item in blocks if item]}


def shared_pages(agent: str = "runs") -> list[dict]:
    """The pages every demo needs and none has to write: the tracked series, the agent and the sources.

    agent: the block that draws the runs, `runs` or `stream`."""
    return [
        board_page("explore", "Explore", "chart", block("explore")),
        board_page("agent", "Agent", "agent", block(agent, 5 if agent == "runs" else 12), block("thread", 7)),
        board_page("about", "How it works", "info", block("sources", 7), block("code", 5)),
    ]


# ---------- what the browser sends back ----------

def clean_limits(sent, rules: list[Rule]) -> dict[str, float]:
    """Only known rules, only finite numbers, only limits that were really moved."""
    if not isinstance(sent, dict):
        return {}
    known = {rule.id: rule.threshold for rule in rules}
    return {key: float(value) for key, value in sent.items()
            if key in known and isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0 and abs(value - known[key]) > 1e-9}


def _source(app: str, state: dict):
    """The tables to read, and one sentence if the upload could not be used."""
    files = state.get("files") if state.get("source") == "csv" else None
    if not isinstance(files, dict) or not files:
        return SavedSample(app), ""
    texts = {str(name): text for name, text in files.items() if isinstance(text, str)}
    if sum(len(text) for text in texts.values()) > MAX_UPLOAD:
        return SavedSample(app), "The files are too large for this demo. Showing the sample data."
    try:
        schema = shell._setup(app, shell._version(app))[0].tables
        return CsvUpload({name: text.encode() for name, text in texts.items()}, schema, reference=SavedSample(app).tables), ""
    except SchemaError as error:
        return SavedSample(app), f"{error}. Showing the sample data."


def context(app: str, state: dict | None = None) -> Ctx:
    state = state or {}
    cfg, rules = shell._setup(app, shell._version(app))
    overrides = clean_limits(state.get("limits"), rules)
    source, problem = _source(app, state)
    try:
        result, tracked = shell._results(app, source, overrides)
    except Exception as error:  # passes the column check but breaks a query
        source, problem = SavedSample(app), f"The metrics could not be computed from these files ({type(error).__name__}). Showing the sample data."
        result, tracked = shell._results(app, source, overrides)
    ctx = Ctx(app, cfg, source, rules, overrides, result, tracked)
    ctx.problem = problem
    return ctx


def clear_saved() -> None:
    for saved in (shell._setup, shell._cycle, shell._history):
        saved.clear()


# ---------- the model ----------

def _iso(value) -> str | None:
    return None if value is None else pd.Timestamp(value).date().isoformat()


def _flag(flag: Flag, note, payload: dict) -> dict:
    return {
        "id": flag.id, "series": f"{flag.rule_id}:{flag.entity}", "rule": flag.rule_id, "entity": flag.entity,
        "label": flag.label, "kind": flag.kind, "severity": flag.severity, "unit": flag.unit, "op": flag.op,
        "actual": round(flag.actual, 6), "limit": round(flag.threshold, 6),
        "expected": _iso(flag.date_expected), "text": note.text, "action": note.action, "owner": note.owner,
        "written_by": note.source_label, "slack": payload,
    }


def _replay(ctx: Ctx, months: list[str]) -> list[dict]:
    """The rules as they would have run each month. The last entry is today's run."""
    runs = []
    for run in shell.history(ctx):
        if run.as_of == ctx.cfg.as_of:
            flags = [_flag(flag, ctx.result.explanations[flag.id], payload)
                     for flag, payload in zip(ctx.result.flags, ctx.result.payloads)]
        else:
            flags = []
            for flag in evaluate(ctx.rules, ctx.source, ctx.app, run.as_of, ctx.overrides):
                note = explain(flag, "template")
                flags.append(_flag(flag, note, build_payload(flag, note, ctx.cfg.channel)))
        seen = [month for month in months if month <= run.as_of.isoformat()]
        if seen:
            runs.append({"date": run.as_of.isoformat(), "month": seen[-1], "checked": run.checked, "flags": flags,
                         "new": run.new, "cleared": run.cleared, "crossed": run.crossed})
    return runs[-REPLAY:]


def _research(ctx: Ctx) -> dict:
    path = app_dir(ctx.app) / "business.yaml"
    if not ctx.cfg.names_company or not path.exists():  # the research is all about one company
        return {"intro": "", "closing": "Every number in this app is fictional.", "groups": []}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    groups = [{"title": group["title"], "items": [{key: str(item.get(key, "")) for key in
              ("driver", "kind", "text", "source", "url", "date", "used_for")} for item in group["items"]]}
              for group in data.get("groups") or []]
    return {"intro": data.get("intro", ""), "closing": data.get("closing", ""), "groups": groups}


def _tables(ctx: Ctx) -> list[dict]:
    tables = ctx.source.tables
    return [{"name": name, "columns": columns, "rows": len(tables[name]),
             "sample": tables[name].head(5).to_csv(index=False)} for name, columns in ctx.cfg.tables.items()]


def _ink(ground: str) -> str:
    """Pure white or black, whichever reads better. On any color one of the two passes 4.5 to 1, which near-black does not."""
    return max(INKS.values(), key=lambda ink: contrast(parse(ink), parse(ground)))


def _theme(brand: dict) -> dict:
    """scene: a picture with a blank sign in it. scene_sign: where the sign is, as left, top, width and height in percent.
    With scene_block, a color, the page draws the sign itself: a flat block down the right edge.
    scene_words: dark for a pale picture. scene_dark: another picture for dark mode, which has to be a dark one."""
    font = brand.get("heading_font", "Archivo")
    query = brand.get("heading_font_query", "").replace(" ", "+")
    corners, flat = brand.get("corners", "round"), brand.get("scene_block", "")
    words, night, bar = brand.get("scene_words", "light"), brand.get("scene_dark", ""), brand.get("bar", "")
    _one_of("The brand's `corners`", "value", corners, CORNERS)
    _one_of("The brand's `scene_words`", "value", words, INKS)
    modes = {mode: {**colors, "glass": f"{glass(parse(colors['tile']), parse(colors['text'])):.0%}",
                    "on-scene": INKS["light" if mode == "dark" and night else words]} for mode, colors in complete(brand).items()}
    return {**modes, "scene": brand.get("scene", ""), "scene_dark": night, "bar": bar, "on_bar": _ink(bar) if bar else "", "block": flat, "sign": [78, 0, 22, 100] if flat else brand.get("scene_sign", [60, 24, 24, 40]),
            "shape": brand.get("scene_shape", 25 / 7), "font": font, "titles": brand.get("titles", "wide" if font == "Archivo" else "plain"),
            "font_url": "" if font == "Archivo" or not query else f"https://fonts.googleapis.com/css2?family={query}&display=swap",
            "radius": brand.get("card_radius", "10px"), "corners": corners, "weight": brand.get("heading_weight", 600),
            "headline": brand.get("headline_colors")}


def _shades(colors: dict[str, str], entities: list[str], focus: str = "") -> dict[str, list[str]]:
    """One fill per entity, the same in every chart, and the ink that can be read on it. `focus` gets the strong color, the
    others steps of the color of ordinary data, `tan` to `tan-edge` in the order of `entities`."""
    rest = [name for name in entities if name != focus]
    first, last = parse(colors["tan"]), parse(colors["tan-edge"])
    fills = {name: mix(last, first, at / max(len(rest) - 1, 1)) for at, name in enumerate(rest)}
    if focus:
        fills[focus] = parse(colors["data"])
    return {name: [to_hex(fill), _ink(to_hex(fill))] for name, fill in fills.items()}


def view_model(ctx: Ctx, board: dict) -> dict:
    """board: {"facts", "measures", "entities", "entity_label", "readings", "pages"} from the demo's own board.py, and `focus`."""
    check_board(board, {rule.id for rule in ctx.rules}, {rule.id for rule in ctx.rules if rule.thresholds})
    cfg, brand = ctx.cfg, ctx.cfg.brand
    months = sorted({row["month"] for row in board["facts"]})
    theme, focus = _theme(brand), board.get("focus", "")
    company, name = cfg.title.split(":")[0], cfg.display_title.split(":")[-1].strip()
    named = cfg.names_company
    return {
        "app": {
            "name": name[:1].upper() + name[1:], "badge": company if named else "", "fictional": "Fictional data",
            "subtitle": cfg.subtitle if named else "All data is fictional.", "about": cfg.about if named else "",
            "links": cfg.links, "as_of": _iso(cfg.as_of), "channel": cfg.channel, "bot": cfg.bot_name,
            "source": ctx.source.name, "problem": ctx.problem,
        },
        "theme": theme,
        "focus": focus,
        "shades": {mode: _shades(theme[mode], board["entities"], focus) for mode in ("light", "dark")},
        "months": months,
        "facts": board["facts"],
        "measures": board["measures"],
        "entities": board["entities"],
        "entity_label": board["entity_label"],
        "readings": board["readings"],
        "rules": [{"id": rule.id, "label": rule.label, "unit": rule.unit, "op": rule.op, "word": limit_word(rule.op),
                   "limit": ctx.overrides.get(rule.id, rule.threshold), "start": rule.threshold, "owner": rule.owner,
                   "action": rule.action, "entity_label": rule.entity_label} for rule in ctx.rules],
        "series": [{"id": item.id, "rule": item.rule_id, "label": item.label, "entity": item.entity, "unit": item.unit,
                    "op": item.op, "limit": round(item.limit, 6), "status": item.status, "headroom": round(item.headroom, 4),
                    "expected": _iso(item.date_expected), "owner": item.owner,
                    "points": [[_iso(day), round(value, 6)] for day, value in item.history]} for item in ctx.tracked],
        "runs": _replay(ctx, months),
        "log": [list(line) for line in monitor.activity(ctx.result, ctx.tracked, ctx.rules, cfg)],
        "tables": _tables(ctx),
        "sql": list_sql(ctx.app),
        "research": _research(ctx),
        "pages": board["pages"],
    }


# ---------- the built kit ----------

def source_stamp() -> str:
    """A fingerprint of the kit's source, so a stale build is caught by a test."""
    digest = hashlib.sha256()
    for path in sorted([*(KIT_SOURCE / "src").rglob("*"), KIT_SOURCE / "package.json", KIT_SOURCE / "vite.config.ts"]):
        if path.is_file() and ".test." not in path.name:
            digest.update(path.relative_to(KIT_SOURCE).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def built_from() -> str:
    return KIT_STAMP.read_text().strip() if KIT_STAMP.exists() else ""


# The kit is one large file that never changes while the app runs, and the model is small and changes often. They travel
# apart, so moving a limit does not send the kit again.
_LOADER = """
export default function () {
  const ready = globalThis.__biKitReady
  if (ready) ready.resolve(BiKit)
  else globalThis.__biKitReady = { promise: Promise.resolve(BiKit), resolve() {} }
}
"""
_BOARD = """
export default function (component) {
  let ready = globalThis.__biKitReady
  if (!ready) {
    let resolve
    const promise = new Promise((done) => { resolve = done })
    ready = globalThis.__biKitReady = { promise, resolve }
  }
  let stop, gone = false
  ready.promise.then((kit) => { if (!gone) stop = kit.render(component) })
  return () => { gone = true; if (stop) stop() }
}
"""
# Streamlit's own frame is not used: the kit draws the whole page.
HOST_CSS = """<style>
  [data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stToolbar"],
  [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stSkeleton"] { display: none !important; }
  [data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: none !important; }
  [data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0 !important; }
  [data-testid="stApp"], [data-testid="stMain"] { background: %s; }
  [data-testid="stMain"]::before { display: none !important; } /* a frame around the whole page when Tab reaches it. Every button has its own ring. */
</style>"""


def tab_icon(brand: dict) -> Image.Image:
    """Three bars in the demo's own colors, so the browser tab does not show Streamlit's logo."""
    colors = complete(brand)["light"]
    icon = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((0, 0, 63, 63), 14, fill=colors["mark"])
    for left, top in ((14, 36), (27, 26), (40, 14)):
        draw.rounded_rectangle((left, top, left + 9, 49), 2, fill=colors["on-mark"])
    return icon


def _kit_file(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"{path.name} is missing. Run `npm install && npm run build` in kit/.")
    return path.read_text(encoding="utf-8")


def _nothing() -> None:
    """The kit's values are read from session state at the top of the next run."""


def run_board(app: str, build) -> None:
    cfg = shell._setup(app, shell._version(app))[0]
    st.set_page_config(page_title=cfg.display_title, page_icon=tab_icon(cfg.brand), layout="wide", initial_sidebar_state="collapsed")
    st.html(HOST_CSS % cfg.brand.get("light", {}).get("page", "#ffffff"))
    state = dict(st.session_state.get("board") or {})
    ctx = context(app, state)
    if state.get("run"):  # the button asks for a real run, so its timings are true
        ctx.result = shell.run_again(ctx)
    model = view_model(ctx, build(ctx))
    loader = st.components.v2.component("bi_kit", js=_kit_file(KIT_JS) + _LOADER, css=_kit_file(KIT_CSS), isolate_styles=False)
    board = st.components.v2.component("bi_board", js=_BOARD, html='<div class="kit-root"></div>', isolate_styles=False)
    loader(key="kit")
    board(key="board", data=model, on_limits_change=_nothing, on_source_change=_nothing, on_files_change=_nothing,
          on_run_change=_nothing)
