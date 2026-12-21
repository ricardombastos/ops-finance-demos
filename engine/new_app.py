"""Start a new demo from the working template.

    python -m engine.new_app acme --company "Acme Robotics" --role "Business Operations Associate"

Creates apps/<slug>/ and sql/<slug>/ with one table, one metric, one rule and one planted
problem, so the new demo runs on the first try. Then replace the pieces with the real story:
see docs/ADDING_A_DEMO.md.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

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
  Portfolio: "https://ricardo-bastos578.netlify.app/#experience"
tables:
  spend: [month, team, spend, budget]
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

PAGES = '''"""Screens that only make sense for this business. Generic ones come from engine/pages_common.py."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine import pages_common as common
from engine import ui
from engine.rules import fmt
from engine.shell import Ctx
from engine.sources import load_sql

APP = "{slug}"


def overview(ctx: Ctx) -> None:
    ui.page_header(ctx.cfg.display_title, ctx.cfg.subtitle)
    frame = ctx.source.query(load_sql(APP, "spend_vs_budget"))
    frame["period"] = pd.to_datetime(frame["period"])
    latest = frame[frame["period"] == frame["period"].max()]
    flagged = {{flag.entity for flag in ctx.result.flags}}

    left, right = st.columns([2, 3], gap="medium")
    with left:
        with st.container(border=True):
            total = latest["spend"].sum() / latest["budget"].sum()
            ui.big_figure("Spend against budget, latest month", fmt(total, "pct"),
                          f"{{fmt(latest['spend'].sum(), 'usd')}} of {{fmt(latest['budget'].sum(), 'usd')}}")
    with right:
        with st.container(border=True):
            fig = go.Figure()
            for team, series in frame.groupby("entity"):
                color = ui.COLORS["accent"] if team in flagged else ui.COLORS["baseline"]
                fig.add_trace(go.Scatter(x=series["period"], y=series["value"], name=team, mode="lines",
                                         line={{"color": color, "width": 2}}))
            ui.show_fig(ui.style_fig(fig, "Spend against budget by team", unit="pct"), key="overview-teams")
        ui.note("A blue line is a team with a flag.")

    st.header("What to know this week")
    common.top_flags(ctx)
'''

APP = '''"""{company} demo. Run: streamlit run apps/{slug}/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.{slug} import pages  # noqa: E402
from engine import pages_common as common  # noqa: E402
from engine.shell import page, run_app  # noqa: E402

run_app("{slug}", {{
    "This week": [
        page("overview", "Overview", pages.overview),
        page("flags", "Flags", common.flags),
        page("slack", "Slack preview", common.slack),
    ],
    "How it works": [
        page("automation", "Data and automation", common.automation),
        page("business", "How this business works", common.business),
        page("about", "About", common.about),
    ],
}})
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


def scaffold(slug: str, company: str, role: str, root: Path | None = None) -> list[Path]:
    if not SLUG.match(slug or ""):
        raise ValueError("Slug must be lowercase letters, digits or underscores, starting with a letter.")
    root = root or repo_root()
    app_folder, sql_folder = root / "apps" / slug, root / "sql" / slug
    if app_folder.exists() or sql_folder.exists():
        raise FileExistsError(f"A demo called {slug} already exists.")
    values = {"slug": slug, "company": company, "role": role}
    files = {
        app_folder / "__init__.py": "",
        app_folder / "config.yaml": CONFIG.format(**values),
        app_folder / "rules.yaml": RULES,
        app_folder / "seed.py": SEED.format(**values),
        app_folder / "pages.py": PAGES.format(**values),
        app_folder / "app.py": APP.format(**values),
        app_folder / "business.yaml": BUSINESS.format(**values),
        app_folder / "explanations.json": "{}\n",
        sql_folder / "spend_vs_budget.sql": SQL,
    }
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return list(files)


def main() -> None:
    parser = argparse.ArgumentParser(description="Start a new demo from the working template.")
    parser.add_argument("slug", help="short folder name, for example acme")
    parser.add_argument("--company", required=True, help="company name as it should read in the title")
    parser.add_argument("--role", required=True, help="role title the demo is a sample of")
    args = parser.parse_args()
    try:
        created = scaffold(args.slug, args.company, args.role)
    except (ValueError, FileExistsError) as error:
        raise SystemExit(str(error))
    for path in created:
        print(f"created {path.relative_to(repo_root())}")
    print(f"\nRun it: streamlit run apps/{args.slug}/app.py\nNext steps: docs/ADDING_A_DEMO.md")


if __name__ == "__main__":
    main()
