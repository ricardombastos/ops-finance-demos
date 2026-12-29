# Adding a demo

The Pika demo is the model. A new demo reuses everything in `engine/` and `kit/` and adds one folder.
Expect about a day: most of it is research and deciding what the story is, not code.

## 1. Research the business first

Write down, with sources, how the company makes money, what it has to watch, and what the role
is asked to do. Mark each point fact or inference. Three or four things the team would want to
be warned about are enough. These become the planted problems.

Rules for every demo:

- Build from inside the company's business. No numbers or content from any past employer.
- All data fictional and labeled. No logos or wordmarks. The company's look goes only in the `brand:` block and the demo's own `scene`, never in `kit/` or `engine/`, with "Built for <company>" and the author always visible.
- Nothing about a company's legal disputes, regulators or real customers.
- No em dashes in any text.

Rules for the one screen that should earn a reply:

- **Pick one check from the posting and follow it end to end**: the record, the evidence, the decision and what happens next.
- **Show the evidence per document.** A verdict alone asks to be trusted. Name the invoice, the bank line and how they were matched.
- **Tie it to an outside total**, such as a bank statement, and name every difference.
- **Leave one thing open for a person** and say why the rules do not decide it.
- **End in something usable**: a file to approve or a message to send.
- **Show the result on the Overview** with a button to the detail. Links to a page inside the hosted app do not work, so
  that button is how a visitor gets there.
- **Prefer a short table to a chart for money that is missing.** Asked for, received, missing. A waterfall was tried here and
  had to be decoded. Keep fees and other normal deductions out of it: they hide the one figure that matters.
- **Freeze the figures a note has quoted** with a test, so the live page still matches the message.

## 2. Start from the template

```bash
.venv/bin/python -m engine.new_app <slug> --company "<Company>" --role "<Role title>" [--scheme <name>]
.venv/bin/streamlit run apps/<slug>/app.py
```

It runs right away with a placeholder table, one planted problem, a scene and a README. `--scheme` starts from a ready-made
look (`python -m engine.schemes list`, needs the network) until you have read the company's own colors from its site.

These come with the kit and need no work: filters, search, limits a visitor can move, CSV upload and Snowflake as data
sources, light and dark, phone layout, the Explore, Agent and How it works pages, and the Slack preview.

## 3. Replace the pieces, in this order

1. **`config.yaml`**: `title` ("Built for <Company>: what it does", the part after the colon is shown in the bar),
   `portfolio_title` (the same without the company), `subtitle`, `as_of` (the day the demo pretends it is: flags and forecasts
   are worked out from it), `channel` and `bot_name` for Slack, `about` and `links` for How it works, and `tables` (table name,
   then columns).
2. **`seed.py`**: `build_tables(seed, stories)` returns one DataFrame per table in the schema.
   With `stories=True` plant the problems. With `stories=False` nothing should fire.
   If the business has history before the window you show, simulate it too (see `apps/corgi/seed.py`).
3. **`sql/<slug>/*.sql`**: one file per metric. Each returns `period`, `entity`, `value`; extra
   columns are kept as evidence. Use window functions with `ROWS BETWEEN`, not date arithmetic,
   so the same file runs on Snowflake and DuckDB.
4. **`rules.yaml`**: one rule per limit. `id` is yours, `metric` is the name of its SQL file, `severity` is high, medium or watch.
   `op` is `>` or `<`. `thresholds` sets a limit per entity, on top of the general `threshold`.
   `forecast_horizon_days` turns on the "at this rate" check. Give each an owner and an action.
   Write `label` in the singular or as a rate ("Cost per parcel"), because sentences read "<label> is past its limit".
   `unit` uses the words listed in [kit/README.md](../kit/README.md). A limit that is only expected to be passed is
   always marked medium, or watch if the rule says watch: `high` is for what has already happened.
5. **`board.py`**: the facts, the measures and the pages, as a list of blocks. [kit/README.md](../kit/README.md) lists
   every block and its options, and `apps/pika/board.py` uses all of them. `*shared_pages()` adds Explore, Agent and
   How it works. Keep the screens only this business needs to one or two: with the Overview and the
   three shared pages that makes six, the most the bar can hold. Anything a visitor can filter is
   added up from `facts`, so facts are counts and money, never rates. Slider answers are worked out ahead in Python.
   Then the look, in the `brand:` block of `config.yaml`: the company's colors per mode, heading font and card radius,
   read from its public site. No logo. Colors and a font alone still read as this template, so redraw the `scene`
   (`apps/<slug>/draw_scene.py`): an original picture in their manner with a blank sign in it, where the live number is
   written. Never copy their artwork. Tests check every app's colors and scene for contrast.
6. **`business.yaml`**: the research from step 1. `kind: fact` needs `source`, `url` and `date`.
   `used_for` says which screen or rule the point shaped.
7. **`explanations.json`**: `{flag key: {"text": "Sentence one.\nSentence two."}}`, on why each flag happened. `python -m engine.cycle --app <slug> --notes` prints
   the key, the figures a note may use and the template text for each flag, and any saved note that no longer matches.
   Write them by hand, or run `--explain claude-live` locally with an API key. With `{}` the template text is used.
8. **`README.md`**: what each screen shows and which problems are planted. **`app.py`**: nothing to change.

## 4. Tests to copy

Copy `tests/test_pika_stories.py`, `tests/test_pika_board.py` and `tests/test_pika_app.py`, rename, and change:

- the exact flag ids you expect with `stories=True`
- that `stories=False` gives no flags
- that every answer in a slider table equals the real calculation
- that the page runs

`tests/test_copy_rules.py` already checks every app for banned wording, and the SQL tests check
every file in `sql/` against the Snowflake dialect.

## 5. Check it by eye

Open every screen, the flag panel, search, limits and data, light and dark, at phone, about 1000px, laptop and wide widths.
Look for: titles that do not match the chart, clipped labels, bars that all look the same length (use dots), the headline
or the number on the sign hard to read, numbers that would not make sense to someone in that industry.

## 6. Add it to the README table

A new demo stays local until Ricardo says to publish it. After a push, open the hosted app. It often updates by itself.
If it still shows the old version, reboot it from share.streamlit.io.
