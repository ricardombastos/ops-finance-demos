"""The model Python hands to the BI kit: every number on screen starts here."""
import json
import math
import re

import pytest

from engine import bi
from engine.config import repo_root
from engine.rules import fmt
from engine.schemes import complete, contrast, parse
from engine.sources import load_sql
from tests import parity

ON_THE_KIT = sorted(path.parent.name for path in (repo_root() / "apps").glob("*/board.py") if not path.parent.name.startswith("zz_"))


@pytest.fixture(scope="module")
def ctx():
    return bi.context("pika")


@pytest.fixture(scope="module")
def model(ctx):
    from apps.pika import board
    return bi.view_model(ctx, board.build(ctx))


def test_the_model_is_plain_json(model):
    text = json.dumps(model, allow_nan=False)
    assert json.loads(text) == model and len(text) < 400_000


def test_every_block_is_one_the_kit_can_draw(model):
    kinds = {item["kind"] for page in model["pages"] for item in page["blocks"]}
    assert kinds <= set(bi.BLOCKS)
    with pytest.raises(ValueError):
        bi.block("pie_in_the_sky")


def test_measures_added_up_from_facts_match_the_sql(ctx, model):
    frame = ctx.source.query(load_sql("pika", "ad_return"))
    last = model["months"][-1]
    want = {row.entity: (row.value, row.reported) for row in frame.itertuples() if str(row.period)[:10] == last}
    measure = next(item for item in model["measures"] if item["id"] == "return")
    for row in model["facts"]:
        if row["month"] == last:
            for reading, expected in zip(("once", "reported"), want[row["entity"]]):
                assert row[measure["num"][reading]] / row[measure["den"][reading]] == pytest.approx(expected)


def test_the_replay_ends_on_todays_flags(ctx, model):
    assert {flag["id"] for flag in model["runs"][-1]["flags"]} == {flag.id for flag in ctx.result.flags}
    assert len(model["runs"]) == 8 and [run["month"] for run in model["runs"]] == model["months"][-8:]


def test_the_replay_shows_when_a_flag_was_new(model):
    first = next(run for run in model["runs"] if any(flag["id"].startswith("counted_twice:Meta") for flag in run["flags"]))
    assert first["month"] == "2026-09-30" and any("Meta" in name for name in first["new"])


def test_flags_carry_their_note_and_slack_message(model):
    for flag in model["runs"][-1]["flags"]:
        assert flag["text"] and flag["owner"].startswith("@") and flag["slack"]["blocks"]
        assert flag["series"] in {series["id"] for series in model["series"]}


def test_limits_from_the_browser_are_checked(ctx):
    rules = ctx.rules
    assert bi.clean_limits({"ad_return": 0.3, "nope": 1, "click_rate": "x", "paid_rate": math.inf}, rules) == {"ad_return": 0.3}
    assert bi.clean_limits("junk", rules) == {} and bi.clean_limits({"ad_return": rules[0].threshold}, rules) == {}


def test_a_moved_limit_changes_the_flags():
    raised = bi.context("pika", {"limits": {"ad_return": 0.30}})
    assert "ad_return:TikTok:now" in {flag.id for flag in raised.result.flags}


def test_a_bad_upload_falls_back_to_the_sample_and_says_why():
    broken = bi.context("pika", {"source": "csv", "files": {"ads": "month,channel\n2026-11-30,Meta\n"}})
    assert broken.source.name == "Sample data" and "missing columns" in broken.problem


def test_uploaded_tables_replace_the_sample(ctx):
    files = {name: frame.to_csv(index=False) for name, frame in ctx.source.tables.items()}
    uploaded = bi.context("pika", {"source": "csv", "files": files})
    assert uploaded.source.name == "CSV upload" and uploaded.problem == ""
    assert {flag.id for flag in uploaded.result.flags} == {flag.id for flag in ctx.result.flags}


def test_an_oversized_upload_is_refused():
    huge = bi.context("pika", {"source": "csv", "files": {"ads": "x" * (bi.MAX_UPLOAD + 1)}})
    assert huge.source.name == "Sample data" and "too large" in huge.problem


def test_portfolio_mode_hides_the_company(monkeypatch):
    monkeypatch.setenv("PORTFOLIO_MODE", "1")
    from apps.pika import board
    bi.clear_saved()
    hidden = bi.context("pika")
    text = json.dumps(bi.view_model(hidden, board.build(hidden)))
    bi.clear_saved()
    assert "Pika" not in text and "pika.art" not in text


def test_the_page_always_says_who_it_is_for_and_that_it_is_fictional(model):
    assert model["app"]["badge"] == "Built for Pika" and model["app"]["fictional"] == "Fictional data"


def test_the_built_kit_is_in_the_repo_and_matches_its_source():
    assert bi.KIT_JS.exists() and bi.KIT_CSS.exists()
    assert bi.built_from() == bi.source_stamp(), "run `npm run build` in kit/"


def test_no_numbers_are_formatted_twice_differently():
    """The browser formats numbers too. Both sides read the same worked examples."""
    saved = json.loads(parity.FILE.read_text())
    assert saved == parity.cases()
    assert all(fmt(value, unit) == text for value, unit, text in saved["fmt"])


def test_python_and_the_kit_name_the_same_blocks():
    registry = (bi.KIT_SOURCE / "src" / "blocks" / "index.ts").read_text().split("= {")[1]
    assert set(re.findall(r"(\w+): \w+", registry)) == set(bi.BLOCKS)


def test_the_kit_holds_no_company_and_no_company_colors():
    """A demo's look comes from its config. Slack's own colors and the ink on a sign are the only ones written in the kit."""
    source = bi.KIT_SOURCE / "src"
    text = "\n".join(path.read_text() for path in source.rglob("*") if path.suffix in (".ts", ".tsx", ".css") and ".test." not in path.name)
    assert not re.search(r"\b(pika|corgi|lance)\b", text, re.I)
    css = re.sub(r"\.k-(slack|msg)[^{]*\{[^}]*\}|--s-\w+: #\w+;", "", (source / "kit.css").read_text())
    css = "\n".join(line for line in css.splitlines() if "k-slack" not in line and "k-msg" not in line)
    assert set(re.findall(r"#[0-9a-fA-F]{3,6}\b", css)) <= {"#fff", "#111", "#45423b", "#000"}


def test_a_block_with_a_missing_option_says_which():
    with pytest.raises(ValueError, match="hero.*board"):
        bi.block("hero", measure="a", measures=["a"], headline={"x": "y"})
    with pytest.raises(ValueError, match="Unknown icon 'rocket'"):
        bi.board_page("x", "X", "rocket")


@pytest.mark.parametrize("kind, options, words", [
    ("rank", {"measure": "a", "title": {}, "rul": "late"}, "rank.*no option 'rul'.*draw, ghost, measure, rule, title"),
    ("explore", {"measure": "a"}, "explore.*no option 'measure'.*takes none"),
    ("attention", {"span": 6}, "attention.*6 wide.*4, 5, 7, 8, 12"),
    ("hero", {"measure": "a", "measures": ["a"], "headline": {}, "board": {"title": "x"}}, "hero.*board.*label"),
    ("abtest", {"version_label": "Sign up", "presets": [{"name": "x", "a": 1, "b": 2, "rate_a": 0.1}]}, "abtest.*presets.*0.*rate_b"),
    ("abtest", {"version_label": "Sign up", "presets": []}, "abtest.*presets.*empty"),
])
def test_an_option_the_kit_would_ignore_is_named(kind, options, words):
    """A misspelled option used to pass, and the page was drawn without it."""
    with pytest.raises(ValueError, match=words):
        bi.block(kind, **options)


def test_every_option_the_kit_reads_is_one_python_accepts():
    """And the other way round, so the list cannot fall behind the kit."""
    names = dict(re.findall(r"(\w+): (\w+)", (bi.KIT_SOURCE / "src" / "blocks" / "index.ts").read_text().split("{")[-1]))
    for kind, component in names.items():
        files = [path for path in (bi.KIT_SOURCE / "src" / "blocks").glob("*.tsx") if f"function {component}(" in path.read_text()]
        body = files[0].read_text().split(f"function {component}(")[1].split("\nexport function ")[0]
        assert set(re.findall(r"block\.(\w+)", body)) - {"span"} == set(bi.takes(kind)), kind


def _flow(**changes) -> dict:
    options = {"steps": [{"id": "price", "label": "Price", "detail": "Cost of a visit", "icon": "tag", "unit": "price", "invert": True}],
               "splits": {"North": {"2026-11-30": {"since": "2026-05-31", "before": 2.0, "after": 3.0, "cause": "price", "steps": {"price": [2.0, 3.0]}}}},
               "advice": {"price": "Ask for a new quote."}, "result": "Cost of an order"}
    return {**options, **changes}


def test_a_complete_flow_passes():
    assert bi.block("flow", **_flow())["result"] == "Cost of an order"


@pytest.mark.parametrize("changes, words", [
    ({"advice": {}}, "flow.*advice.*price"),
    ({"steps": [{"id": "price", "label": "Price", "icon": "tag", "unit": "price"}]}, "flow.*steps.*0.*detail"),
    ({"steps": [{**_flow()["steps"][0], "unit": "percent"}]}, "flow.*unit 'percent'"),
    ({"splits": {"North": {"2026-11-30": {"since": "2026-05-31", "before": 2.0, "after": 3.0, "steps": {}}}}}, "flow.*North.*2026-11-30.*cause"),
    ({"splits": {"North": {"2026-11-30": {"since": "2026-05-31", "before": 2.0, "after": 3.0, "cause": None, "steps": {}}}}}, "flow.*North.*2026-11-30.*price"),
])
def test_a_flow_with_a_hole_in_it_is_named(changes, words):
    with pytest.raises(ValueError, match=words):
        bi.block("flow", **_flow(**changes))


def _board(**changes) -> dict:
    """The smallest board with two ways of counting. Each test breaks one thing in it."""
    board = {
        "facts": [{"month": "2026-11-30", "entity": name, "good": 9.0, "better": 8.0, "all": 10.0} for name in ("North", "South")],
        "entities": ["North", "South"], "entity_label": "Depot",
        "readings": [{"id": "raw", "label": "Raw"}, {"id": "fixed", "label": "Fixed"}],
        "measures": [{"id": "share", "label": "Share", "unit": "pct", "num": {"raw": "good", "fixed": "better"}, "den": {"raw": "all", "fixed": "all"}}],
        "pages": [bi.board_page("overview", "Overview", "home",
                  bi.block("hero", measure="share", measures=["share"], headline={"raw": "a", "fixed": "b"}, board={"label": "Share"}),
                  bi.block("rank", measure="share", title={"same": "a", "raw": "b", "fixed": "c"}))],
    }
    return {**board, **changes}


def _with(index: int, **options) -> dict:
    board = _board()
    board["pages"][0]["blocks"][index].update(options)
    return board


def test_a_complete_board_passes_the_check():
    bi.check_board(_board(), {"on_time"})


def test_a_measure_counted_one_way_needs_one_title():
    """Its order cannot change with the reading, so asking for the other titles would be asking for dead text."""
    board = _with(1, title={"same": "a"})
    board["measures"][0]["num"] = {"raw": "good", "fixed": "good"}
    bi.check_board(board, {"on_time"})


@pytest.mark.parametrize("board, words", [
    (_with(1, title={"raw": "b", "fixed": "c"}), "rank.*title.*same"),
    (_with(1, title={"same": "a"}), "rank.*title.*raw, fixed"),
    (_with(0, headline={"raw": "a"}), "hero.*headline.*fixed"),
    (_with(1, measure="speed"), "rank.*measure 'speed'.*share"),
    (_with(0, measures=["share", "speed"]), "hero.*measure 'speed'"),
    (_with(1, rule="late"), "rank.*rule 'late'.*on_time"),
    (_with(1, draw="pie"), "rank.*draw.*bars, dots"),
    (_board(measures=[{"id": "share", "label": "Share", "unit": "percent", "num": {"raw": "good", "fixed": "good"}}]), "unit 'percent'.*pct"),
    (_board(measures=[{"id": "share", "label": "Share", "unit": "count", "num": {"raw": "good"}}]), "share.*num.*fixed"),
    (_board(measures=[{"id": "share", "label": "Share", "unit": "count", "num": {"raw": "good", "fixed": "goood"}}]), "share.*'goood'.*facts"),
])
def test_a_mistake_in_a_board_is_named_before_the_page_is_drawn(board, words):
    """The kit would only show an empty page. Python says what is wrong and what it could have been."""
    with pytest.raises(ValueError, match=words):
        bi.check_board(board, {"on_time"})


def test_a_hero_can_add_a_line_for_each_month_and_a_button():
    bi.check_board(_with(0, line={"2026-11-30": "Two words."}, go={"page": "overview", "label": "See it"}), {"on_time"})
    with pytest.raises(ValueError, match="hero.*`line`.*2026-12-31.*2026-11-30"):
        bi.check_board(_with(0, line={"2026-12-31": "Two words."}), {"on_time"})
    with pytest.raises(ValueError, match="hero.*opens the page 'plan'"):
        bi.check_board(_with(0, go={"page": "plan", "label": "See it"}), {"on_time"})
    with pytest.raises(ValueError, match="hero.*`go`.*label"):
        bi.block("hero", measure="a", measures=["a"], headline={"x": "y"}, board={"label": "z"}, go={"page": "overview"})


def test_corners_and_headline_weight_come_from_the_brand():
    plain, chosen = bi._theme({}), bi._theme({"corners": "square", "heading_weight": 300})
    assert (plain["corners"], plain["weight"]) == ("round", 600)
    assert (chosen["corners"], chosen["weight"]) == ("square", 300)
    with pytest.raises(ValueError, match="corners.*'pointy'.*round, square"):
        bi._theme({"corners": "pointy"})
    guide = (bi.KIT_SOURCE / "README.md").read_text()
    assert all(f"`{name}`" in guide for name in ("corners", "heading_weight"))


def test_the_sign_can_be_a_block_of_color_drawn_by_the_page():
    plain, block = bi._theme({}), bi._theme({"scene_block": "#74b2e4"})
    assert (plain["block"], block["block"]) == ("", "#74b2e4")
    assert block["sign"] == [78, 0, 22, 100]
    assert "`scene_block`" in (bi.KIT_SOURCE / "README.md").read_text()


def _bubble(**changes) -> dict:
    board = _board(measures=[*_board()["measures"], {"id": "good", "label": "Good", "unit": "count", "num": {"raw": "good", "fixed": "better"}},
                             {"id": "all", "label": "All", "unit": "count", "num": {"raw": "all", "fixed": "all"}}])
    board["pages"][0]["blocks"] = [bi.block("bubble", 7, **{"x": "all", "y": "share", "size": "good", "title": {"same": "a"}, **changes})]
    return board


def _pie(**changes) -> dict:
    board = _bubble()
    board["pages"][0]["blocks"] = [bi.block("pie", 5, **{"measure": "good", "against": "all", "title": {"same": "a"}, **changes})]
    return board


def test_a_bubble_and_a_pie_pass_the_check():
    for board in (_bubble(), _pie(), _bubble(title={"raw": "a", "fixed": "b"}), _pie(title={"2026-11-30": "a"}), _pie(title={"same": "a", "2026-11-30": "b"})):
        bi.check_board(board, set())


@pytest.mark.parametrize("board, words", [
    (_bubble(size="speed"), "bubble.*measure 'speed'.*share, good, all"),
    (_pie(against="speed"), "pie.*measure 'speed'"),
    (_pie(measure="share"), "pie.*'share' is a rate.*parts of a whole"),
    (_pie(against="share"), "pie.*'share' is a rate"),
    (_bubble(title={"raw": "a"}), "bubble.*title.*same"),
    (_pie(title={"same": "a", "2026-12-31": "b"}), "pie.*title.*2026-12-31.*2026-11-30"),
])
def test_a_mistake_in_a_bubble_or_a_pie_is_named(board, words):
    with pytest.raises(ValueError, match=words):
        bi.check_board(board, set())


def test_one_entity_can_keep_the_strong_color():
    """The same color means the same entity in every chart, and a filter or a new month never repaints it."""
    colors = complete({"light": {"tan": "#d6c7ba", "tan-edge": "#9c8674", "data": "#00301c"}})["light"]
    shades = bi._shades(colors, ["A", "B", "C", "D"], "D")
    assert shades["D"] == ["#00301c", "#ffffff"] and (shades["A"][0], shades["C"][0]) == ("#d6c7ba", "#9c8674")
    assert len({fill for fill, _ in shades.values()}) == 4
    assert bi._shades(colors, ["D", "A", "B", "C"], "D") == {name: shades[name] for name in "DABC"}, "the place of the strong one changes nothing"
    assert bi._shades(colors, ["A", "D"], "D")["A"][0] == "#d6c7ba", "one other is ordinary data, as in a ranking"
    bi.check_board(_board(focus="North"), set())
    with pytest.raises(ValueError, match="focus.*'West'.*North, South"):
        bi.check_board(_board(focus="West"), set())


@pytest.mark.parametrize("app", [None, *ON_THE_KIT])
def test_four_shades_can_be_told_apart(app):
    """In a pie they touch. Each step is at least a fifth stronger than the one before, and the palest shows on its tile."""
    from engine.config import load_app
    for mode, colors in complete(load_app(app).brand if app else {}).items():
        steps = [contrast(parse(fill), parse(colors["tile"])) for fill, _ in list(bi._shades(colors, list("ABCD"), "D").values())[:3]]
        assert steps[0] >= 1.4 and all(after >= before * 1.2 for before, after in zip(steps, steps[1:])), (mode, steps)


@pytest.mark.parametrize("app", [None, *ON_THE_KIT])
def test_a_figure_can_be_read_on_every_shade(app):
    from engine.config import load_app
    brand, names = load_app(app).brand if app else {}, [f"Row {number}" for number in range(8)]
    for colors in complete(brand).values():
        for count in range(1, 9):
            for fill, ink in bi._shades(colors, names[:count], names[0]).values():
                assert contrast(parse(fill), parse(ink)) >= 4.5, (fill, ink)


def test_the_words_on_a_pale_picture_are_dark():
    """White words on a cream picture cannot be read. A picture of its own for dark mode is a dark one again."""
    def ink(**brand) -> list[str]:
        theme = bi._theme(brand)
        return [theme[mode]["on-scene"] for mode in ("light", "dark")]
    assert ink() == ["#ffffff", "#ffffff"]
    assert ink(scene_words="dark") == ["#000000", "#000000"]
    assert ink(scene_words="dark", scene_dark="data:x") == ["#000000", "#ffffff"]
    assert bi._theme({"scene_dark": "data:x"})["scene_dark"] == "data:x"
    with pytest.raises(ValueError, match="scene_words.*'grey'.*light, dark"):
        bi._theme({"scene_words": "grey"})


def test_the_top_bar_can_be_a_solid_strip():
    plain, black, pale = bi._theme({}), bi._theme({"bar": "#000000"}), bi._theme({"bar": "#ffd58a"})
    assert (plain["bar"], black["bar"], black["on_bar"]) == ("", "#000000", "#ffffff")
    assert pale["on_bar"] == "#000000", "the words on the strip follow its color"
    guide = (bi.KIT_SOURCE / "README.md").read_text()
    assert all(f"`{name}`" in guide for name in ("bar", "scene_words", "scene_dark"))


def test_a_what_if_chart_can_show_its_limit():
    chart = {"x": "hours", "title": "Saved, by hours"}
    assert bi.block("whatif", **_whatif(chart={**chart, "limit": 25}))["chart"]["limit"] == 25
    with pytest.raises(ValueError, match="whatif.*limit.*number"):
        bi.block("whatif", **_whatif(chart={**chart, "limit": "25"}))


def test_a_what_if_chart_can_space_its_options_by_value():
    """1,000 to 2,000 and 7,500 to 10,000 drawn as equal steps would bend a straight line."""
    chart = {"x": "hours", "title": "Saved, by hours"}
    assert bi.block("whatif", **_whatif(chart={**chart, "scale": "value"}))["chart"]["scale"] == "value"
    with pytest.raises(ValueError, match="whatif.*scale.*steps, value"):
        bi.block("whatif", **_whatif(chart={**chart, "scale": "log"}))
    with pytest.raises(ValueError, match="whatif.*'hours'.*numbers that rise"):
        axes = [{**axis, "options": axis["options"][::-1]} if axis["id"] == "hours" else axis for axis in _whatif()["axes"]]
        bi.block("whatif", **_whatif(axes=axes, chart={**chart, "scale": "value"}))


def test_one_shaded_limit_cannot_stand_for_a_limit_per_entity():
    """The rank block draws a single zone. With `thresholds` that zone would be wrong for some of the rows."""
    board = _with(1, rule="on_time")
    bi.check_board(board, {"on_time"})
    with pytest.raises(ValueError, match="rank.*'on_time'.*limit per entity.*leave out `rule`"):
        bi.check_board(board, {"on_time"}, per_entity={"on_time"})


def test_the_guide_lists_every_option():
    guide = (bi.KIT_SOURCE / "README.md").read_text()
    for kind in bi.BLOCKS:
        for name in bi.takes(kind):
            assert f"`{name}`" in guide, f"kit/README.md does not explain `{name}` of `{kind}`"
    listed = re.search(r"Icons, for pages and steps: `([^`]+)`", guide).group(1).split()
    assert set(listed) == bi.ICONS
    for name in [*bi.CALL, *bi.STEP, *bi.SPLIT, *bi.PRESET, *bi.ITEM, *bi.SUM, *bi.TONES]:
        assert f'"{name}"' in guide or f"`{name}`" in guide, name


def test_the_units_python_accepts_are_the_ones_the_kit_draws():
    line = re.search(r"export type Unit = (.+)", (bi.KIT_SOURCE / "src" / "types.ts").read_text()).group(1)
    assert set(re.findall(r'"(\w+)"', line)) == set(bi.UNITS)
    guide = (bi.KIT_SOURCE / "README.md").read_text()
    assert all(f"`{unit}`" in guide for unit in bi.UNITS), "kit/README.md has to list every unit"


def _whatif(**changes) -> dict:
    options = {"axes": [{"id": "crew", "label": "Crew", "control": "choice", "default": 0, "options": [{"value": 1, "label": "One"}, {"value": 2, "label": "Two"}]},
                        {"id": "hours", "label": "Hours", "control": "slider", "default": 1, "options": [{"value": 4, "label": "4"}, {"value": 8, "label": "8"}]}],
               "cells": [[10, 8, 12, 0], [20, 15, 25, 0], None, [30, 22, 38, 0]], "calls": [{"name": "Do it", "tone": "go", "text": "Yes.", "note": "{crew} for {hours}: {value}."}],
               "figures": [{"label": "Saved", "unit": "usd"}], "chart": {"x": "hours", "title": "Saved, by hours"}, "method": ["A line."], "empty": "Not with {crew}."}
    return {**options, **changes}


def test_a_what_if_can_be_about_anything():
    assert bi.block("whatif", **_whatif())["axes"][0]["id"] == "crew"


@pytest.mark.parametrize("changes, words", [
    ({"cells": [[1, 0, 2, 0]]}, "whatif.*1 cells.*4"),
    ({"cells": [[1, 0, 2, 0], [1, 0, 2, 0], None, [1, 0, 2, 0, 5]]}, "whatif.*cell 3.*value, low, high, call"),
    ({"cells": [[1, 0, 2, 0], [1, 0, 2, 0], None, [1, 0, 2, 7]]}, "whatif.*cell 3.*call 7"),
    ({"chart": {"x": "days", "title": "x"}}, "whatif.*axis 'days'.*crew, hours"),
    ({"calls": [{"title": "Do it", "why": "Yes.", "icon": "check"}]}, "whatif.*calls.*0.*name, tone, text"),
    ({"calls": [{"name": "Do it", "tone": "good", "text": "Yes."}]}, "whatif.*tone 'good'.*go, wait, stop"),
    ({"figures": [{"label": "Saved"}]}, "whatif.*figures.*0.*unit"),
    ({"method": "A line."}, "whatif.*method.*list"),
    ({"axes": [{**_whatif()["axes"][0], "control": "menu"}, _whatif()["axes"][1]]}, "whatif.*control 'menu'.*choice, slider"),
    ({"axes": [{**_whatif()["axes"][0], "default": 5}, _whatif()["axes"][1]]}, "whatif.*crew.*default"),
])
def test_a_wrong_table_of_answers_is_named(changes, words):
    with pytest.raises(ValueError, match=words):
        bi.block("whatif", **_whatif(**changes))


def _worklist(**changes) -> dict:
    item = {"name": "Shop", "detail": "No. 1", "value": 5, "tone": "go", "status": "Pay", "facts": [{"label": "Due", "value": 5, "unit": "usd"}], "why": "It is due."}
    return {"title": "To pay", "unit": "usd", "items": [{**item, **changes}]}


def test_a_worklist_may_be_empty():
    assert bi.block("worklist", **_worklist())["items"][0]["status"] == "Pay"
    assert bi.block("worklist", title="To pay", unit="usd", items=[])["items"] == []


@pytest.mark.parametrize("changes, words", [
    ({"tone": "good"}, "worklist.*Shop.*tone 'good'.*go, wait, stop"),
    ({"facts": []}, "worklist.*Shop.*facts.*empty"),
    ({"facts": [{"label": "Due", "value": 5, "unit": "euro"}]}, "worklist.*Due.*unit 'euro'"),
])
def test_a_wrong_worklist_is_named(changes, words):
    with pytest.raises(ValueError, match=words):
        bi.block("worklist", **_worklist(**changes))


def test_a_worklist_cannot_open_a_row_it_does_not_have():
    with pytest.raises(ValueError, match="worklist.*opens row 3"):
        bi.block("worklist", **_worklist(), open=3)


@pytest.mark.parametrize("changes, words", [
    ({"rows": []}, "table.*rows.*empty"),
    ({"go": {"page": "x"}}, "table.*go.*label"),
    ({"columns": ["Shop", "Due"]}, "table.*Shop.*2 figures for 1"),
])
def test_a_wrong_table_is_named(changes, words):
    given = {"title": "Due", "unit": "usd", "columns": ["Shop", "Due", "Missing"], "rows": [{"name": "Shop", "status": "Pay", "tone": "go", "values": [5, 0]}]}
    assert bi.block("table", **given)["span"] == 12
    with pytest.raises(ValueError, match=words):
        bi.block("table", **{**given, **changes})


def _bridge(*steps, **more) -> dict:
    return {"title": "Walk", "unit": "usd", "steps": [{"label": "Start", "value": 10, "total": True}, *steps], **more}


END = {"label": "End", "value": 7, "total": True}


@pytest.mark.parametrize("given, words", [
    (_bridge({"label": "Lost", "value": -2}, END), "bridge.*'End' add up to 8.00, not 7.00"),
    (_bridge({"label": "Lost", "value": -3}), "bridge.*last.*total"),
    (_bridge({"label": "Lost", "value": -3, "tone": "bad"}, END), "bridge.*Lost.*tone 'bad'"),
])
def test_a_bridge_that_does_not_add_up_is_named(given, words):
    with pytest.raises(ValueError, match=words):
        bi.block("bridge", **given)
    assert bi.block("bridge", **_bridge({"label": "Lost", "value": -3}, END))["span"] == 12


def test_the_browser_tab_has_an_icon_in_the_demos_own_colors():
    icon = bi.tab_icon({"light": {"mark": "#ff0000", "on-mark": "#00ff00"}})
    assert icon.size == (64, 64) and icon.getpixel((32, 5))[:3] == (255, 0, 0)


def test_python_knows_every_icon_the_kit_has():
    source = (bi.KIT_SOURCE / "src" / "icons.tsx").read_text().split("const ICONS = {")[1].split("}")[0]
    assert set(re.findall(r"(\w+):", source)) == bi.ICONS


def test_an_upload_with_almost_nothing_in_it_still_gives_a_page():
    """The template a visitor downloads has five rows per table."""
    from apps.pika import board
    sample = {name: frame.head(5).to_csv(index=False) for name, frame in bi.context("pika").source.tables.items()}
    ctx = bi.context("pika", {"source": "csv", "files": sample})
    model = bi.view_model(ctx, board.build(ctx))
    json.dumps(model, allow_nan=False)
    assert model["app"]["problem"] or model["app"]["source"] != "Sample data"
    assert model["runs"]
