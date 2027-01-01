# ARQ demo

A working sample of the Strategy & Operations role: which points offer in Brazil kept customers, what the next one
should pay, and which lines of the points bill are not owed.

All data is fictional. Limits are fictional planning limits. Nothing here is ARQ's data or a view on its results.

```bash
.venv/bin/streamlit run apps/arq/app.py
```

## Screens

- **Overview**: what each offer costs per customer kept, what needs attention, cost per person against the share still
  active (press play to see where each offer came from), who takes the money and who stays, and the points bill in four
  rows. The 10,000-point offer has the same color in every chart.
- **Next offer**: sliders for the points, who stays and the price of points. Run it, Change it or Do not run, with a note
  to copy.
- **Points bill**: the partner's bill checked line by line against the offer's own rules, with real examples, a message
  to copy and the list as a file. One question is left open, because the rules cannot answer it.
- **Explore**: every series the agent watches, as a chart, a table or a CSV.
- **Agent**: a run drawn from the data through each rule to its alerts, past runs, and the Slack messages the team would
  get. A preview only.
- **How it works**: what I read (fact or inference, with sources), the SQL and the rules file.

The screens are blocks from the [BI kit](../../kit/README.md), listed in `board.py`. The sums are in `offers.py`, and
tests check them. `scene.webp` and `scene-dark.webp` are drawn by `python -m apps.arq.draw_scene`.

## Planted problems in the sample data

| Flag | Kind | What is happening |
| --- | --- | --- |
| Cost per customer kept, 10,000 points | Past the limit now | Most people left once they had their points |
| Charged but not owed, 10,000 points | Past the limit now | 290 people had changed the dollars back before the check |
| Cost per customer kept, 5,500 points | At this rate | Fewer people are active each month, so it reaches the limit in April |
| Share credited within 30 days, 10,000 points | Under the floor now | A busy week, and 471 people waited longer than promised |

Another 212 lines charge a second offer for people who had already been paid for one. They stay under the limit, so they
are on the Points bill page and raise no flag.

`build_tables(stories=False)` returns a calm quarter where no rule fires. Tests check both.
