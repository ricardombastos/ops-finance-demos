# Corgi demo

A working sample of the Strategic Projects Associate role: a weekly portfolio monitor across
several insurance carriers, and a tool for deciding whether to launch a new line.

All data is fictional. Limits are fictional planning limits. Nothing here is Corgi's data or a
view on Corgi's results.

```bash
.venv/bin/streamlit run apps/corgi/app.py
```

## Screens

- **This week**: the answer in one sentence, each flag as a row with its trend, then the book and each line against its limit.
- **Slack**: the message the team would get. A preview only.
- **Portfolio**: growth and channels, or claims development with where each quarter should land.
- **New line**: sliders, recommendation, payback, capital needed, and a drafted memo.
- **How it works**: what I read (fact or inference, with sources), the run cycle, the SQL and the rules file.

Limits and the data source are the two buttons at the top of every screen.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Trucking claim frequency, Central | Past the limit now | Frequency has climbed since June |
| Broker share, small business | At this rate | Brokers are heading past half of new premium |
| Cyber net loss ratio | At this rate | Rising two points a month, limit reached in late February |
| Premium to capital, admitted carrier | At this rate | New carrier growing faster than its capital |

`build_tables(stories=False)` returns a calm book where no rule fires. Tests check both.
