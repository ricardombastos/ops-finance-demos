"""The Overview, Next offer and Points bill pages: every figure on them against a separate calculation."""
import io

import pandas as pd
import pytest

from apps.arq import board
from apps.arq.offers import check_bill, next_offer
from apps.arq.seed import build_tables
from engine import bi
from engine.rules import fmt
from engine.sources import SampleDuckDB, load_sql

MARCH = pd.Timestamp("2027-03-31")


@pytest.fixture(scope="module")
def ctx():
    return bi.context("arq")


@pytest.fixture(scope="module")
def pages(ctx):
    return {page["key"]: page for page in bi.view_model(ctx, board.build(ctx))["pages"]}


def one(pages, page, kind):
    return next(item for item in pages[page]["blocks"] if item["kind"] == kind)


def cell_at(data, *values):
    """The answer for one choice per slider."""
    index = 0
    for axis, value in zip(data["axes"], values):
        index = index * len(axis["options"]) + [option["value"] for option in axis["options"]].index(value)
    return data["cells"][index]


def test_pages_in_order(pages):
    assert list(pages) == ["overview", "next", "bill", "explore", "agent", "about"]


def test_every_answer_in_the_table_is_the_real_calculation(pages):
    data = one(pages, "next", "whatif")
    first, after, stay, price = ([option["value"] for option in axis["options"]] for axis in data["axes"])
    cells = iter(data["cells"])
    for a in first:
        for b in after:
            for c in stay:
                for d in price:
                    found, (value, low, high, call, months, least) = next_offer(a, b, c, d, 84), next(cells)
                    assert [value, low, high, months] == pytest.approx([found.cost, found.low, found.high, found.months], abs=0.01)
                    assert least == pytest.approx(min(found.least, 1), abs=0.001)
                    assert data["calls"][call]["name"] == ("Run it" if found.high <= 84 else "Do not run" if found.low > 84 else "Change it")
    assert next(cells, None) is None


def test_it_opens_on_the_offer_the_overview_suggests(ctx, pages):
    data = one(pages, "next", "whatif")
    picked = [axis["options"][axis["default"]]["value"] for axis in data["axes"]]
    assert picked == [3_500, 1, 0.24, 29]
    value, *_, call, months, least = cell_at(data, *picked)
    assert data["calls"][call]["name"] == "Run it" and round(value) == 73
    assert one(pages, "overview", "hero")["line"]["2027-03-31"] == "3,500 for the first $100, then 1 per dollar. $73 per customer kept."


def test_the_sliders_give_back_the_cost_of_the_real_offers(ctx, pages):
    """Someone will set them to December's offer and compare with the Overview."""
    data = one(pages, "next", "whatif")
    frame = ctx.source.query(load_sql("arq", "cost_per_kept"))
    now = frame[frame["period"] == MARCH].set_index("entity")
    for points, offer, stay in ((10_000, "10,000 points", 0.24), (3_500, "3,500 points", 0.41)):
        assert now.loc[offer, "still_active"] / now.loc[offer, "people"] == pytest.approx(stay)
        assert cell_at(data, points, 0, stay, 29)[0] == pytest.approx(now.loc[offer, "value"], abs=0.5)


def test_a_moved_limit_moves_the_verdicts():
    moved = bi.context("arq", {"limits": {"cost_per_kept": 60}})
    after = {page["key"]: page for page in board.build(moved)["pages"]}
    data = one(after, "next", "whatif")
    assert data["chart"]["limit"] == 60
    assert data["calls"][cell_at(data, 3_500, 1, 0.24, 29)[3]]["name"] == "Do not run"
    # the Overview may not recommend it without saying the same
    assert one(after, "overview", "hero")["line"]["2027-03-31"].endswith("$73 per customer kept, still over the $60 limit.")


def test_the_headline_line_says_what_was_known_each_month(pages):
    line = one(pages, "overview", "hero")["line"]
    assert line["2027-01-31"] == "In January, 72% were still active, and most were waiting for their points."
    assert line["2027-02-28"] == "In February, 41% were still active. Most had their points by then."


def test_the_bill_page_adds_up(ctx, pages):
    data = one(pages, "bill", "worklist")
    billed, owed, not_owed, open_ = (figure["value"] for figure in data["summary"])
    assert billed == pytest.approx(ctx.source.tables["bill"]["amount_usd"].sum()) and billed == pytest.approx(owed + not_owed)
    by_status = pd.Series({(item["status"], item["detail"]): item["value"] for item in data["items"]})
    assert by_status["Not owed"].sum() == pytest.approx(not_owed)
    assert by_status["Pay"].sum() == pytest.approx(owed) and by_status["Your call"].sum() == pytest.approx(open_)
    assert (f"{billed / 1000:.1f}", f"{owed / 1000:.1f}", f"{not_owed / 1000:.1f}", round(open_)) == ("540.1", "521.6", "18.5", 3256)


def test_every_result_is_what_the_lines_above_it_add_up_to(pages):
    for item in one(pages, "bill", "worklist")["items"]:
        if item["status"] != "Your call":
            first, second, last = (line["value"] for line in item["facts"])
            assert last == pytest.approx(first - second) and item["value"] == pytest.approx(last), item["detail"]


def earned(ctx) -> pd.DataFrame:
    """Who earned an offer and what it cost, worked out from the rows themselves and not from the monthly sums the page adds up:
    $100 still held at the check, then the offer's own formula, less the fee."""
    rows = ctx.source.tables["customers"].merge(ctx.source.tables["offers"], on="offer")
    rows = rows[rows["held_usd"] >= 100].set_index("customer_id")
    points = (rows["points"] + rows["points_per_usd"] * rows["held_usd"].floordiv(1)).clip(upper=rows["most_points"])
    return rows.assign(cost=(points * rows["usd_per_1000_points"] / 1000).round(2) - rows["fee_usd"])


def test_the_circles_and_the_pies_say_what_the_raw_rows_say(ctx, pages):
    people, active, bill = earned(ctx), ctx.source.tables["activity"], ctx.source.tables["bill"]
    joined, cost = people["offer"].value_counts(), people.groupby("offer")["cost"].sum()
    circles, pie = one(pages, "overview", "bubble"), one(pages, "overview", "pie")
    for month in ("2027-01-31", "2027-02-28", "2027-03-31"):
        kept = people["offer"].reindex(active.loc[active["month"] == month, "customer_id"]).value_counts()
        money = bill[bill["credited_date"] <= month].groupby("offer")["amount_usd"].sum()
        most, fewest = (cost / joined).idxmax(), (kept / joined).idxmin()
        assert most in circles["title"][month] and fewest in circles["title"][month]
        assert ("and keeps" in circles["title"][month]) == (most == fewest)
    assert [f"{column['10,000 points'] / column.sum():.0%}" for column in (money, kept)] == ["61%", "27%"]
    assert (most, fewest) == ("10,000 points", "10,000 points")
    assert pie["title"] == {"same": "{share} of the money, {against} of the customers kept"}


def test_the_circles_take_the_bars_above_them_apart(ctx):
    """Cost per person divided by the share still active is the cost per customer kept: $50 over 24% is the $210 on the sign."""
    data = board.build(ctx)
    measures, people = {item["id"]: item for item in data["measures"]}, earned(ctx)
    read = lambda row, name: row[measures[name]["num"]["now"]] / row[measures[name]["den"]["now"]]
    for row in data["facts"]:
        assert read(row, "each") == pytest.approx(people.loc[people["offer"] == row["entity"], "cost"].mean())
        assert read(row, "each") / read(row, "active") == pytest.approx(read(row, "cost"))
    dear = next(row for row in data["facts"] if (row["month"], row["entity"]) == ("2027-03-31", "10,000 points"))
    assert [round(read(dear, "each"), 1), round(read(dear, "active"), 2), round(read(dear, "cost"))] == [50.3, 0.24, 210]
    shown = [fmt(read(row, "each"), measures["each"]["unit"]) for row in data["facts"] if row["month"] == "2027-03-31"]
    assert shown == ["$0.38", "$50.30", "$17.23", "$27.39"], "in cents, so the division on screen comes out right"
    here = ctx.source.tables["activity"].query("month == @MARCH")["customer_id"]
    assert sum(row[measures["kept"]["num"]["now"]] for row in data["facts"] if row["month"] == "2027-03-31") == here.isin(people.index).sum() == 5_412


def test_every_chart_gives_the_same_offer_the_strong_color(ctx, pages):
    model = bi.view_model(ctx, board.build(ctx))
    assert model["focus"] == "10,000 points" and one(pages, "overview", "hero")["headline"]["now"] == "Pay the {last} in two steps."
    for mode in ("light", "dark"):
        fills = [fill for fill, _ in model["shades"][mode].values()]
        assert len(set(fills)) == 4 and model["shades"][mode]["10,000 points"][0] == model["theme"][mode]["data"]


def test_the_panels_are_plain_and_no_blue_is_left(ctx):
    """Ricardo, January 1, 2027: panels with numbers are not green, and the blue behind $210 was bad. Green marks one offer only."""
    theme = bi.view_model(ctx, board.build(ctx))["theme"]
    parts = lambda color: [int(color[at:at + 2], 16) for at in (1, 3, 5)]
    for name in ("page", "tile", "card", "border", "border-strong", "line", "hot", "hot-edge"):
        assert len(set(parts(theme["dark"][name]))) == 1, f"{name} has a tint in dark mode"
    assert theme["light"]["tile"] == "#ffffff"
    everything = [color for mode in ("light", "dark") for color in theme[mode].values() if color.startswith("#")] + [theme["block"], theme["bar"]]
    assert not [color for color in everything if parts(color)[2] > max(parts(color)[:2]) + 8], "a blue is left"
    assert [name for name, color in theme["dark"].items() if color.startswith("#") and parts(color)[1] > parts(color)[0] + 8] == ["data"]


def test_the_overview_table_and_the_bill_page_agree(pages):
    table, bill = one(pages, "overview", "table"), one(pages, "bill", "worklist")
    billed, owed, not_owed = (sum(row["values"][place] for row in table["rows"]) for place in range(3))
    assert [billed, owed, not_owed] == pytest.approx([figure["value"] for figure in bill["summary"][:3]])
    assert table["title"] == f"Pay ${owed:,.0f} of the ${billed:,.0f} billed" and table["rows"][0]["name"] == "10,000 points"


def test_the_open_question_gives_both_sides(ctx, pages):
    item = next(item for item in one(pages, "bill", "worklist")["items"] if item["status"] == "Your call")
    active = ctx.source.tables["activity"]
    march = set(active.loc[active["month"] == MARCH, "customer_id"])
    people = ctx.source.tables["customers"]
    mine = people[(people["card_spend_usd"] > 0) & (people["held_usd"] < 100)]
    assert len(mine) == 64 and mine["customer_id"].isin(march).sum() == 41
    assert "41 of the 64" in item["why"] and "$79 per customer kept" in item["why"]
    assert "For:" in item["note"] and "Against:" in item["note"]


def test_the_file_holds_every_line_that_is_not_owed(ctx, pages):
    saved = pd.read_csv(io.StringIO(one(pages, "bill", "worklist")["download"]["text"]))
    lines = check_bill(ctx.source.tables)
    assert sorted(saved["line_id"]) == sorted(lines.loc[lines["reason"] != "Owed", "line_id"]) and len(saved) == 502


def test_the_examples_are_real_lines(ctx, pages):
    """Each one is a person in the table, and the page says about them what the table says."""
    people = ctx.source.tables["customers"].set_index("customer_id")
    for item in one(pages, "bill", "worklist")["items"]:
        for row in item["trail"]:
            steps = {step["label"]: step["value"] for step in row["steps"]}
            person = people.loc[int(row["name"].split()[1])]
            for label, column in {"Converted": "converted_usd", "Changed back": "changed_back_usd", "Spent on the card": "card_spend_usd", "Held at the check": "held_usd"}.items():
                assert steps.get(label, person[column]) == person[column]


def test_a_calm_month_says_so():
    tables = build_tables(stories=False)
    tables["bill"] = tables["bill"][check_bill(tables)["reason"].eq("Owed").to_numpy()].reset_index(drop=True)
    tables["customers"] = tables["customers"].query("card_spend_usd == 0 or held_usd >= 100").reset_index(drop=True)
    items = board.points_bill(tables, MARCH)
    assert items["title"] == "Every line is owed" and [item["status"] for item in items["items"]] == ["Pay"]
    assert "download" not in items and board.bill_table(tables, MARCH)["title"].startswith("Pay all of the $")


def test_a_line_that_fits_no_rule_is_shown_and_not_paid():
    tables = build_tables()
    tables["bill"].loc[len(tables["bill"])] = ["B99999", 1, "5,500 points", 5_500, MARCH, 27.98]
    found = [item for item in board.points_bill(tables, MARCH)["items"] if item["status"] == "Ask"]
    assert [(item["name"], item["value"]) for item in found] == [("5,500 points", 27.98)]


def test_uploaded_tables_give_the_same_pages(ctx, pages):
    """Dates and blanks have to survive a trip through CSV."""
    files = {name: frame.to_csv(index=False) for name, frame in ctx.source.tables.items()}
    uploaded = bi.context("arq", {"source": "csv", "files": files})
    assert uploaded.source.name == "CSV upload" and uploaded.problem == ""
    again = {page["key"]: page for page in bi.view_model(uploaded, board.build(uploaded))["pages"]}
    assert again["overview"] == pages["overview"] and again["bill"] == pages["bill"]


def test_the_page_stays_light(ctx):
    import json
    assert len(json.dumps(bi.view_model(ctx, board.build(ctx)))) < 400_000


def test_calm_data_draws_every_page():
    calm = bi.context("arq")
    calm.source = SampleDuckDB(build_tables(stories=False))
    assert len(board.build(calm)["pages"]) == 6
