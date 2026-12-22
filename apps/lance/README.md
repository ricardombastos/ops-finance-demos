# Lance demo

A working sample of the Chief of Staff role: a weekly monitor across installs, accounts, billing,
security reviews and vendors, and a tool for deciding whether a new hotel group can be promised a date.

All data is fictional, including every hotel group. Limits are fictional planning limits. Nothing here
is Lance's data or a view on Lance's results.

```bash
.venv/bin/streamlit run apps/lance/app.py
```

## Screens

- **Monitor**: everything the agent watches, with runs and an activity log.
- **Tracked metrics**: one page per rule, with every item under it, its trend, limit and pace.
- **Slack**: the message the team would get. A preview only.
- **Weekly brief**: hotels, revenue, the account with two warnings, and the Monday note to the CEO.
- **New hotel group**: sliders, an answer (commit, phase it, or move the date), crews needed, and a memo.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

Limits and the data source are in the sidebar. Light is the default, with a dark switch. Colors are set
under `brand:` in `config.yaml`, and the rest of the look is in `look.css`. The hotel drawings are original.
No logo or artwork from the company is used.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Days to live, older phone systems | Past the limit now | Installs have slowed since the summer |
| Security reviews, management companies | At this rate | Longer questionnaires every month |
| Calls resolved, Calder Stays | At this rate | Staff are needed more often since June |
| Late invoices, Calder Stays | At this rate | The same group began paying late |

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
