# Corgi demo

A working sample of the Strategic Projects Associate role: a weekly portfolio monitor across
several insurance carriers, and a tool for deciding whether to launch a new line.

All data is fictional. Limits are fictional planning limits. Nothing here is Corgi's data or a
view on Corgi's results.

```bash
.venv/bin/streamlit run apps/corgi/app.py
```

## Screens

- **Monitor**: one dashboard of everything the agent watches. Summary (every tracked series with its limit, room left and trend), Runs (the rules replayed on each earlier month, with what was new or cleared), and Agent activity (what the last run did, step by step).
- **Tracked metrics**: one page per rule, with every item under it, its trend, limit and pace.
- **Slack preview**: the message the team would get. A preview only.
- **Portfolio**: the book, growth and channels, and claims development.
- **New line**: sliders, recommendation, payback, capital needed, and a drafted memo.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

Limits and the data source are in the sidebar. The app follows your light or dark setting, in the
company's colors (set under `brand:` in `config.yaml`; no logo is used; the mascot loads from their site and is credited).

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Trucking claim frequency, Central | Past the limit now | Frequency has climbed since June |
| Broker share, small business | At this rate | Brokers are heading past half of new premium |
| Cyber net loss ratio | At this rate | Rising two points a month, limit reached in late February |
| Premium to capital, admitted carrier | At this rate | New carrier growing faster than its capital |

`build_tables(stories=False)` returns a calm book where no rule fires. Tests check both.
