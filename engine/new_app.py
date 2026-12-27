"""Start a new demo from the working template.

    python -m engine.new_app acme --company "Acme Robotics" --role "Business Operations Associate" [--scheme supabase]

Creates apps/<slug>/ and sql/<slug>/ with one table, one metric, one rule and one planted problem, drawn by the BI kit
in kit/, so the new demo runs on the first try. Then replace the pieces with the real story: see docs/ADDING_A_DEMO.md.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from engine import scene, schemes
from engine.config import repo_root

SLUG = re.compile(r"^[a-z][a-z0-9_]*$")

CONFIG = '''title: "Built for {company}: operations monitor"
portfolio_title: "Operations monitor with early-warning flags"
subtitle: "A working sample of the {role} role. All data is fictional."
as_of: 2026-12-14
channel: "#ops-weekly"
bot_name: "Ops monitor"
about: "Built by Ricardo Bastos, Minerva University, graduating May 2027, as a working sample of the {role} role."
links:
  LinkedIn: "https://www.linkedin.com/in/ricardo-martins-de-bastos/"
  Portfolio: "https://ricardombastos.com"
tables:
  spend: [month, team, spend, budget]
'''

LOOK_TO_READ = '''# The company's look, read from its public site: colors for both modes, heading font, card radius, and a scene.
# apps/pika/config.yaml is the model. Whatever is left out comes from the neutral scheme in engine/schemes.py.
# `python -m engine.schemes show <name>` prints a ready-made block. A test checks that text stays readable.
'''

LOOK_GIVEN = '''# A ready-made scheme to start from. Replace its colors with the company's own as you find them on its site.
# A test checks that text stays readable.
'''

DRAW_SCENE = '''"""Draws scene.webp, the picture behind the headline.

    python -m apps.{slug}.draw_scene

This draws the starter picture. Draw something from the company's world instead, with code and never with its artwork:
picture = scene.Scene(top, low), then .box(), .ridge() and .sign(). Keep the left side dark and the sign light.
"""
from engine import scene
from engine.config import app_dir, load_app

if __name__ == "__main__":
    brand = load_app("{slug}").brand
    path = app_dir("{slug}") / "scene.webp"
    picture = scene.starter(brand)
    picture.save(path)
    print("\\n".join(scene.problems(path, brand["scene_sign"])) or f"Drew {{path.name}}. Words can be read on it.")
'''

README = '''# {company} demo

A working sample of the {role} role. All data is fictional. Nothing here is {company} data.

```bash
.venv/bin/streamlit run apps/{slug}/app.py
```

## Screens

- **Overview**: say what a visitor learns here in one line.
- **Explore**: every series the agent watches, as a chart, a table or a CSV.
- **Agent**: past runs, a button that runs the rules again, and the Slack messages the team would get. A preview only.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The screens are blocks from the [BI kit](../../kit/README.md), listed in `board.py`.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Spend against budget, Support | At this rate | Support spend climbs three points a month |

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
'''

RULES = '''# Limits are fictional planning limits for this demo.
rules:
  - id: spend_vs_budget
    label: "Spend against budget"
    metric: spend_vs_budget
    unit: pct
    op: ">"
    threshold: 1.10
    forecast_horizon_days: 120
    severity: medium
    owner: "@finance-lead"
    action: "Review open commitments with the team lead before month end"
    entity_label: "Team"
'''

SQL = '''-- Spend as a share of budget, by team and month.
-- Every metric returns period, entity and value. Extra columns are kept as evidence.
SELECT
    month AS period,
    team AS entity,
    SUM(spend) / NULLIF(SUM(budget), 0) AS value,
    SUM(spend) AS spend,
    SUM(budget) AS budget
FROM spend
GROUP BY month, team
ORDER BY period, entity
'''

SEED = '''"""Fictional sample data for this demo. Replace with tables shaped like the real business.

With stories=True one problem is planted so the flags have something to find.
With stories=False nothing should fire. Keep both: the tests rely on it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2025-12-31", "2026-11-30", freq="ME")
TEAMS = {{"Sales": 400_000, "Support": 250_000, "Engineering": 900_000}}


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    rows = []
    for position, month in enumerate(MONTHS):
        for team, budget in TEAMS.items():
            share = 0.92 + rng.normal(0, 0.002)
            if stories and team == "Support":
                # Story: Support spend climbs three points a month over the last six months.
                share = 1.00 - 0.03 * min(5, len(MONTHS) - 1 - position) + rng.normal(0, 0.001)
            rows.append((month, team, budget * share, float(budget)))
    return {{"spend": pd.DataFrame(rows, columns=["month", "team", "spend", "budget"])}}
'''

BOARD = '''"""The board: what is measured, and which blocks go on which page. The kit in kit/ draws it.

Everything a visitor can filter is added up from `facts` in the browser, so facts are plain counts and money, never rates.
"""
from __future__ import annotations

import pandas as pd

from engine.bi import block, board_page, shared_pages
from engine.shell import Ctx
from engine.sources import load_sql

APP = "{slug}"
COUNTS = ["spend", "budget"]
# One entry per way of counting. With two, the page gets a switch between them (see apps/pika/board.py).
READINGS = [{{"id": "actual", "label": "Actual"}}]
MEASURES = [
    {{"id": "spend", "label": "Spend", "unit": "usd", "num": {{"actual": "spend"}}}},
    {{"id": "budget", "label": "Budget", "unit": "usd", "num": {{"actual": "budget"}}}},
    {{"id": "used", "label": "Spend against budget", "unit": "pct", "num": {{"actual": "spend"}}, "den": {{"actual": "budget"}}}},
]


def build(ctx: Ctx) -> dict:
    frame = ctx.source.query(load_sql(APP, "spend_vs_budget"))
    frame["month"] = pd.to_datetime(frame["period"]).dt.strftime("%Y-%m-%d")
    return {{
        "facts": [{{"month": row["month"], "entity": row["entity"], **{{name: float(row[name]) for name in COUNTS}}}}
                  for row in frame.to_dict("records")],
        "entities": sorted(frame["entity"].unique().tolist()),
        "entity_label": "Team",
        "readings": READINGS,
        "measures": MEASURES,
        "pages": [
            board_page(
                "overview", "Overview", "home",
                block("hero", measure="used", measures=["spend", "budget", "used"],
                      headline={{"actual": "{{leader}} is closest to its limit"}}, board={{"label": "Of budget"}}),
                block("rank", 7, measure="used", rule="spend_vs_budget",
                      title={{"same": "{{leader}} uses the most of its budget"}}),
                block("attention", 5),
            ),
            *shared_pages(),
        ],
    }}
'''

APP = '''"""{company} demo. Run: streamlit run apps/{slug}/app.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Streamlit Cloud can keep imported modules in memory after it picks up new code. If any source file is newer than the
# copy that was loaded, drop the loaded copies so this run imports the new code.
_stamp = max(path.stat().st_mtime for folder in ("engine", "apps") for path in (ROOT / folder).rglob("*.py"))
if getattr(sys, "_founder_demo_stamp", _stamp) != _stamp and "pytest" not in sys.modules:
    for name in [name for name in sys.modules if name == "engine" or name.startswith(("engine.", "apps."))]:
        del sys.modules[name]
sys._founder_demo_stamp = _stamp

from apps.{slug} import board  # noqa: E402
from engine.bi import run_board  # noqa: E402

# Python works out the numbers, the kit in kit/ draws the pages listed in board.py.
run_board("{slug}", board.build)
'''

BUSINESS = '''intro: >-
  What I read about how {company} works, and how each point shaped this demo. Facts carry their
  source. Inferences are my own reasoning and are marked as such.
closing: >-
  Every number in this app is fictional. Nothing here is {company} data.
groups:
  - title: Replace this section
    items:
      - driver: One thing that drives this business
        kind: inference
        text: Replace with a fact from a public page (kind fact, with source, url and date) or your own reasoning.
        source: Placeholder
        used_for: Say which screen or rule this point shaped.
'''


def scaffold(slug: str, company: str, role: str, root: Path | None = None, brand: dict | None = None) -> list[Path]:
    if not SLUG.match(slug or ""):
        raise ValueError("Slug must be lowercase letters, digits or underscores, starting with a letter.")
    root = root or repo_root()
    app_folder, sql_folder = root / "apps" / slug, root / "sql" / slug
    if app_folder.exists() or sql_folder.exists():
        raise FileExistsError(f"A demo called {slug} already exists.")
    values = {"slug": slug, "company": company, "role": role}
    look = {**(brand or {}), "scene": "scene.webp", "scene_sign": scene.SIGN}
    files = {
        app_folder / "__init__.py": "",
        app_folder / "config.yaml": CONFIG.format(**values) + (LOOK_GIVEN if brand else LOOK_TO_READ) + schemes.as_yaml(look),
        app_folder / "rules.yaml": RULES,
        app_folder / "seed.py": SEED.format(**values),
        app_folder / "board.py": BOARD.format(**values),
        app_folder / "draw_scene.py": DRAW_SCENE.format(**values),
        app_folder / "README.md": README.format(**values),
        app_folder / "app.py": APP.format(**values),
        app_folder / "business.yaml": BUSINESS.format(**values),
        app_folder / "explanations.json": "{}\n",
        sql_folder / "spend_vs_budget.sql": SQL,
    }
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    scene.starter(look).save(app_folder / "scene.webp")
    return [*files, app_folder / "scene.webp"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Start a new demo from the working template.")
    parser.add_argument("slug", help="short folder name, for example acme")
    parser.add_argument("--company", required=True, help="company name as it should read in the title")
    parser.add_argument("--role", required=True, help="role title the demo is a sample of")
    parser.add_argument("--scheme", help="a ready-made color scheme to start from (python -m engine.schemes list)")
    args = parser.parse_args()
    try:
        brand = schemes.from_theme(schemes.fetch(f"themes/{args.scheme}")) if args.scheme else None
        created = scaffold(args.slug, args.company, args.role, brand=brand)
    except (ValueError, FileExistsError, OSError) as error:
        raise SystemExit(str(error))
    for path in created:
        print(f"created {path.relative_to(repo_root())}")
    print(f"\nRun it: streamlit run apps/{args.slug}/app.py\nNext steps: docs/ADDING_A_DEMO.md")


if __name__ == "__main__":
    main()
