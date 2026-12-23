# Pika demo

A working sample of the Growth Analytics Intern role: where the next ad dollar goes, which step broke
when a channel gets expensive, and whether an A/B test can be trusted.

All data is fictional except the public plan prices. Limits are fictional planning limits. Nothing here is
Pika's data or a view on Pika's results.

```bash
.venv/bin/streamlit run apps/pika/app.py
```

## Screens

- **Monitor**: every series the agent watches, with runs and an activity log.
- **Tracked metrics**: one page per rule, with its trend, limit and pace.
- **Slack**: the message the team would get. A preview only.
- **Next dollar**: return per channel with each payment counted once, a budget move with its 95% range, and a note.
- **Diagnose**: splits the change in cost per paying user into ad price, ad, page and product.
- **A/B check**: is the split fair, is the test big enough, is it more than luck.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The math for the last three is in `growth.py`, with no page code, and `tests/test_pika_growth.py` checks it.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Payments counted twice, Meta | Past the limit now | Since September the server repeats payments the browser already sent |
| Return per ad dollar, TikTok | At this rate | Follows from the clicks below |
| Clicks per 1,000 views, TikTok | At this rate | The same ads have run since the summer |
| Visits that sign up, App page | At this rate | Hits creator launches hardest, since most of their visits land there |

`build_tables(stories=False)` returns a calm company where no rule fires. Tests check both.
