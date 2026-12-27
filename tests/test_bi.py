"""The model Python hands to the BI kit: every number on screen starts here."""
import json
import math
import re

import pytest

from engine import bi
from engine.rules import fmt
from engine.sources import load_sql
from tests import parity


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
