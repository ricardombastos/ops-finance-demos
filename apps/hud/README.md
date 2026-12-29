# HUD demo

A working sample of the Finance Operations Associate role: which budget line is really over once late bills are
counted, which invoices to chase, and which seller payouts the bank can back.

All data is fictional except the public fees and terms. Limits are fictional planning limits, apart from the public
$50,000 account limit. Nothing here is HUD's data or a view on HUD's results.

```bash
.venv/bin/streamlit run apps/hud/app.py
```

## Screens

- **Overview**: budget used by line, on the bills received or with the bills still to come, what needs attention, and
  the month end entry for each missing bill.
- **Payouts**: each request is followed sale by
  sale from the app to the bank line behind it, then paid, paid in part or held. The list can be downloaded for approval,
  and the month is tied to the bank statement. The Overview shows what each seller asked for, what the bank received and what is
  missing.
- **Invoices**: every open invoice, most urgent first, the sellers who wait for it, and an email to copy.
- **Explore**: every series the agent watches, as a chart, a table or a CSV.
- **Agent**: a run drawn from the data through each rule to its alerts, past runs, a button that runs the rules again, and the Slack messages the team would get. A preview only.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The screens are blocks from the [BI kit](../../kit/README.md), listed in `board.py`. The invoice and payout sums are in
`billing.py`, and tests check them.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Budget used, Compute | Past the limit now | Work moved to a second cloud provider whose bill arrives after month end |
| Oldest unpaid statement, Lab Birch | Past the limit now | September's statement was never paid |
| Marked paid, not in the bank, Lab Cedar | Past the limit now | One transfer arrived short and one never arrived |
| Payout request waiting, Seller Slate | Past the limit now | Nobody has looked at the request for 11 days |
| Owed on account, Lab Maple | At this rate | Purchases grow every month and near the account limit |

Two bank lines test the matching and raise no flag: one full transfer with a blank reference, matched by payer and amount,
and $4,250 that no invoice explains, which backs no payout.

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
