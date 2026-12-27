# Pika demo

A working sample of the Growth Analytics Intern role: where the next ad dollar goes, which step broke
when a channel gets expensive, and whether an A/B test can be trusted.

All data is fictional except the public plan prices. Limits are fictional planning limits. Nothing here is
Pika's data or a view on Pika's results.

```bash
.venv/bin/streamlit run apps/pika/app.py
```

## Screens

- **Overview**: the best channel, the key figures, what needs attention, and which step made a paying user cost more.
  Filter by channel, by month, or by how payments are counted, and everything on the page follows.
- **Explore**: every series the agent watches, as a chart, a table or a CSV.
- **Budget**: what happens if money moves between two channels, with a 95% range and a note to copy.
- **A/B test**: is the split fair, is the test big enough, is it more than luck.
- **Agent**: past runs, a button that runs the rules again, and the Slack messages the team would get. A preview only.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The screens are blocks from the [BI kit](../../kit/README.md), listed in `board.py`. The budget and cost math is in
`growth.py`, the A/B math in `engine/abtest.py`, and tests check both.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Payments counted twice, Meta | Past the limit now | Since September the server repeats payments the browser already sent |
| Return per ad dollar, TikTok | At this rate | Follows from the clicks below |
| Clicks per 1,000 views, TikTok | At this rate | The same ads have run since the summer |
| Visits that sign up, App page | At this rate | Hits creator launches hardest, since most of their visits land there |

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
