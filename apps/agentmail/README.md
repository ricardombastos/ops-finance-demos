# AgentMail demo

A working sample of the Founding Strategy & Operations Associate role: which customers make or lose money, and what a
price change would do.

Plan prices, limits and supplier prices are public. Customers and their usage are fictional. Limits are fictional planning
limits. Nothing here is AgentMail's data or a view on AgentMail's results.

```bash
.venv/bin/streamlit run apps/agentmail/app.py
```

## Screens

- **Overview**: profit per customer by type, what needs attention, and who loses money. Switch between email cost only and
  full cost.
- **Explore**: every series the agent watches, as a chart, a table or a CSV.
- **Change prices**: a ceiling on Developer inboxes, the price of an extra inbox and the price of Startup, against today's
  prices, with a range and a note to copy.
- **Compare plans**: what one customer would pay on each plan, before and after the December change.
- **Agent**: past runs, a button that runs the rules again, and the Slack messages the team would get. A preview only.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The screens are blocks from the [BI kit](../../kit/README.md), listed in `board.py`. The price math is in `pricing.py`, and
tests check it against the SQL.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Gross margin, Document intake 03 and 08 | Past the limit now | Large attachments pile up under unlimited storage |
| Gross margin, Document intake | At this rate | The same two customers pull the whole type down |
| Pay less on Developer, Inbox per user | Past the limit now | The inbox add-on halved in December |

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
