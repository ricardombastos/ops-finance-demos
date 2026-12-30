# SnapMagic demo

A working sample of the Business Operations Lead role: who owes money and why, which work was never billed, which seats
nobody uses, and what is left before the month can close.

All data is fictional. Limits are fictional planning limits. Nothing here is SnapMagic's data or a view on its results.

```bash
.venv/bin/streamlit run apps/snapmagic/app.py
```

## Screens

- **Overview**: who to call first, what is owed and overdue, what needs attention, and the aging report.
- **Collections**: every open invoice with the reason it is open and an email to copy, and the month's cash walk tied to
  the invoice list.
- **Close**: four month-end checks (all work billed, receipts in, software reviewed, payroll matched), each with the sums
  behind it and a message to copy, and the seats nobody uses, by tool.
- **Explore**: every series the agent watches, as a chart, a table or a CSV.
- **Agent**: a run drawn from the data through each rule to its alerts, past runs, and the Slack messages the team would get. A preview only.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The screens are blocks from the [BI kit](../../kit/README.md), listed in `board.py`. The sums are in `finance.py`, and tests check them.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Oldest unpaid invoice, Distributor Heron | Past the limit now | September's invoice waits for a purchase order number |
| Work done, not billed, Supplier Cedar | Past the limit now | December's campaign is on no invoice |
| Spending with no receipt, Sales | Past the limit now | Most of the December receipts never came in |
| Software spend a month, All tools | At this rate | Two tools gain a seat every month that nobody uses |

Two late payers raise no flag: one always pays about three weeks late, and one paid half and asked a question.

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
