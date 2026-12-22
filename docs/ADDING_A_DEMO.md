# Adding a demo

The Corgi demo is the model. A new demo reuses everything in `engine/` and adds one folder.
Expect about a day: most of it is research and deciding what the story is, not code.

## 1. Research the business first

Write down, with sources, how the company makes money, what it has to watch, and what the role
is asked to do. Mark each point fact or inference. Three or four things the team would want to
be warned about are enough. These become the planted problems.

Rules for every demo:

- Build from inside the company's business. No numbers or content from any past employer.
- All data fictional and labeled. No logos or wordmarks. The company's look (colors, type, card shape, shadow) goes only in the `brand:` block, with "Built for <company>" and the author always visible.
- Nothing about a company's legal disputes, regulators or real customers.
- No em dashes in any text.

## 2. Start from the template

```bash
.venv/bin/python -m engine.new_app <slug> --company "<Company>" --role "<Role title>"
.venv/bin/streamlit run apps/<slug>/app.py
```

It runs right away with a placeholder table and one planted problem.

## 3. Replace the pieces, in this order

1. **`config.yaml`**: title, subtitle, Slack channel, and the table schema (table name, then columns).
2. **`seed.py`**: `build_tables(seed, stories)` returns one DataFrame per table in the schema.
   With `stories=True` plant the problems. With `stories=False` nothing should fire.
   If the business has history before the window you show, simulate it too (see `apps/corgi/seed.py`).
3. **`sql/<slug>/*.sql`**: one file per metric. Each returns `period`, `entity`, `value`; extra
   columns are kept as evidence. Use window functions with `ROWS BETWEEN`, not date arithmetic,
   so the same file runs on Snowflake and DuckDB.
4. **`rules.yaml`**: one rule per limit. `op` is `>` or `<`. `thresholds` sets a limit per entity.
   `forecast_horizon_days` turns on the "at this rate" check. Give each an owner and an action.
5. **`pages.py`**: only the screens this business needs, built from the pieces in `engine/ui.py`
   (`section`, `tiles`, `figures`, `flag_rows`, `table`) and `engine/charts.py` (`trend_card`, `mini_card`, `meter_card`). Monitor, one page per rule, the
   Slack preview and "How it works" come from the engine with no code. Keep extra screens to one or two, three at most.
   Add a `brand:` block in `config.yaml`: the company's colors per mode (`light`, `dark`), heading font
   and corner radius, read from its public site. No logo. `heading_font_query` loads a Google font in the right sizes.
   `body_font_query` does the same for body text. Colors and a font alone still read as this template, so carry over
   the company's signature shapes too: `stylesheet: look.css` (loaded last, only for this app) and `art: art.svg`
   (an original line drawing beside the Monitor title). Both files live in the app folder. Never copy the company's own
   artwork. See `apps/lance/look.css`.
   `tests/test_ui.py` checks every app's colors for contrast.
6. **`business.yaml`**: the research from step 1. `kind: fact` needs `source`, `url` and `date`.
   `used_for` says which screen or rule the point shaped.
7. **`explanations.json`**: optional. Run `python -m engine.cycle --app <slug> --explain claude-live`
   locally with an API key to write it, or leave it as `{}` and the template text is used.
8. **`app.py`**: list the pages.

## 4. Tests to copy

Copy `tests/test_corgi_stories.py` and `tests/test_corgi_app.py`, rename, and change:

- the exact flag ids you expect with `stories=True`
- that `stories=False` gives no flags
- that every page renders

`tests/test_copy_rules.py` already checks every app for banned wording, and the SQL tests check
every file in `sql/` against the Snowflake dialect.

## 5. Check it by eye

Open every screen and every open panel, light and dark, at phone, about 1000px, laptop and wide widths. Look for: legends over titles, clipped
labels, numbers that would not make sense to someone in that industry.

## 6. Add it to the README table

A new demo stays local until Ricardo says to publish it. After a push, the hosted app needs a manual reboot
before it shows the change.
