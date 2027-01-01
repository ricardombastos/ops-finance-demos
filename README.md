# Ops and finance demos

Small working samples of a role, one per company. Each demo is built from inside the company's
business: fictional data shaped by public research, the metrics that matter there, limits that
raise flags now and ahead of time, and the Slack message the team would get.

All data is fictional. Nothing here is any company's real data, and no demo sends anything to Slack.

## Run a demo

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/streamlit run apps/corgi/app.py
```

Headless run, the way a scheduler would call it:

```bash
.venv/bin/python -m engine.cycle --app corgi --out out/
```

Tests:

```bash
.venv/bin/python -m pytest -q
```

## How it is put together

```
engine/              shared by every demo, knows nothing about any company
  sources.py         sample data in DuckDB, CSV upload, or Snowflake (same SQL for all three)
  rules.py           limits from a config file, checked now and projected forward
  forecast.py        the "at this rate" projection
  explain.py         two-line explanation per flag; rejects any number the engine did not produce
  slack.py           Slack Block Kit payloads and the on-page preview
  cycle.py           load, flag, explain, write messages; also the command-line entry point
  bi.py              turns a demo's board into one model for the BI kit, and checks it
  bi_dist/           the built kit, committed, so running a demo needs no Node
  schemes.py         ready-made color schemes, and any tweakcn theme as a brand block
  scene.py           draws the picture behind the headline, and checks that words can be read on it
  abtest.py          is an A/B result strong enough to act on
  shell.py           saved results and data sources; also the page frame of the two older demos
  pages_common.py    screens every demo gets: monitor, one page per tracked metric, Slack preview, how it works
  monitor.py         every tracked series, run history, and the log of one run
  ui.py              the look: colors, tiles, controls
  charts.py          the charts, drawn as plain HTML and SVG
  new_app.py         starts a new demo from the template
kit/                 the BI kit: dashboard blocks in React (see kit/README.md)
apps/<slug>/         one folder per demo
  config.yaml        title, as-of date, Slack channel, table schema
  rules.yaml         the limits
  seed.py            fictional sample data, with and without planted problems
  board.py           what is measured, and which blocks go on which page (pages.py in the two older demos)
  business.yaml      what was read about the business, fact or inference, with sources
  app.py             the list of pages (about 25 lines)
sql/<slug>/*.sql     one file per metric, written for Snowflake, tested on DuckDB
```

## Add a demo for another company

```bash
.venv/bin/python -m engine.new_app acme --company "Acme Robotics" --role "Business Operations Associate"
.venv/bin/streamlit run apps/acme/app.py
```

That gives a running demo with one table, one metric, one rule and one planted problem.
The screens come from the [BI kit](kit/README.md). [docs/ADDING_A_DEMO.md](docs/ADDING_A_DEMO.md) walks through turning it into the real thing.

## Demos

| Demo | Role it samples | Status |
| --- | --- | --- |
| [Corgi](apps/corgi/README.md) | Strategic Projects Associate | [Live](https://portfolio-monitor-demo.streamlit.app) |
| [Lance](apps/lance/README.md) | Chief of Staff | [Live](https://hotel-ops-monitor-demo.streamlit.app) |
| [Pika](apps/pika/README.md) | Growth Analytics Intern | [Live](https://growth-monitor-demo.streamlit.app) |
| [HUD](apps/hud/README.md) | Finance Operations Associate | [Live](https://budget-monitor-demo.streamlit.app) |
| [AgentMail](apps/agentmail/README.md) | Founding Strategy & Operations Associate | [Live](https://pricing-monitor-demo.streamlit.app) |
| [SnapMagic](apps/snapmagic/README.md) | Business Operations Lead | [Live](https://close-monitor-demo.streamlit.app) |
| [ARQ](apps/arq/README.md) | Strategy & Operations | [Live](https://offer-monitor-demo.streamlit.app) |

## Portfolio mode

Set `PORTFOLIO_MODE=1` and each demo shows a neutral title with no company name, no mascot and no company research, for use as a work sample.
