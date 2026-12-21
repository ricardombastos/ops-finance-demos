# Corgi demo

A working sample of the Strategic Projects Associate role: a weekly portfolio monitor across
several insurance carriers, and a tool for deciding whether to launch a new line.

All data is fictional. Limits are fictional planning limits. Nothing here is Corgi's data or a
view on Corgi's results.

```bash
.venv/bin/streamlit run apps/corgi/app.py
```

## Screens

- **Overview**: net loss ratio against plan, each line against its limit, the three things to know.
- **Flags**: what is past its limit, and what will be at this rate, each with its chart.
- **Slack preview**: the message the team would get. A preview only.
- **Growth and mix**: premium by vertical, broker share, quote-to-bind by channel.
- **Claims development**: claims triangle and where each quarter should land.
- **New-line evaluation**: sliders, verdict, payback, capital needed, and a drafted memo.
- **Data and automation**: the run cycle, the SQL behind each metric, the rules file.
- **How this business works**: what I read, marked fact or inference, with sources.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Trucking claim frequency, Central | Past the limit now | Frequency has climbed since June |
| Broker share, small business | At this rate | Brokers are heading past half of new premium |
| Cyber net loss ratio | At this rate | Rising two points a month, limit reached in late February |
| Premium to capital, admitted carrier | At this rate | New carrier growing faster than its capital |

`build_tables(stories=False)` returns a calm book where no rule fires. Tests check both.
