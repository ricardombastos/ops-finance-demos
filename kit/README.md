# BI kit

A small library of dashboard blocks. A demo lists the blocks it wants in Python, and the kit draws them. Python works
out every number and sends one plain model; the kit holds no company name, no company color and no formula (the A/B
check is the one exception, and tests compare it with the Python version).

```
apps/<slug>/board.py   facts, measures and the pages (Python)
engine/bi.py           turns that into one model, and checks it
kit/src/blocks/        one React component per block
engine/bi_dist/        the built kit, committed, so running a demo needs no Node
```

## Start a demo

```bash
.venv/bin/python -m engine.new_app acme --company "Acme" --role "Operations Associate" --scheme supabase
.venv/bin/streamlit run apps/acme/app.py
```

`python` below means the one in `.venv`. A second git worktree has none: stay in the worktree and call the main
checkout's `.venv/bin/python` by its full path, or the old engine runs. `--scheme` and `engine.schemes` read
tweakcn.com, so they need the network.

## The model

- `facts`: `{"month": "2026-11-30", "entity": "Meta", "spend": 25900.0, ...}`, one row per month and entity, with plain
  counts and money. Never a rate. The browser adds them up, so a filter can never average an average.
- `measures`: `{"id", "label", "unit", "num": {reading: field}, "den": {reading: field}, "good": "up" | "down"}`. Leave
  out `den` for a plain total. `good` sets the sort and which changes are red.
- `unit`, the same words here and in `rules.yaml`: `pct` 0.915 reads 91.5%, `ratio` 0.42x, `usd` $81.1K, `price` $3.68,
  `count` 1,359, `rate` 10.7, `days` 12 days, `weeks` 3 weeks. A change in `pct` is shown in points.
- `readings`: `{"id", "label"}`, the ways of counting. One entry means no switch. With two, put the raw one first and
  the corrected one last.
- `entities`, `entity_label`: who is compared, and the word for it ("Channel", "Team").
- `pages`: `board_page(key, title, icon, *blocks)`. `*shared_pages()` adds Explore, Agent and How it works.

## Blocks

`block(kind, span, **options)`. A row is 12 wide, and 12 is the default: use 7 and 5 (or 8 and 4) for two blocks side by
side. `hero`, `whatif`, `worklist` and `abtest` lay out their own tiles and always fill the row. A missing, misspelled or unknown
option stops the app with a message that names it and says what it could have been. It cannot tell whether a number or a
sentence is right.

| Block | Shows | Options |
| --- | --- | --- |
| `hero` | The answer in one line on the scene, and the key figures | `measure`, `measures` (3 or 4 ids), `headline` (`{reading id: text}`, may use `{leader}`), `board` (`{"label"}`, the words under the number on the sign). Optional: `line`, `go` (see below) |
| `rank` | One measure by entity, best first. Click a row to filter the page | `measure`, `title`. Optional: `rule` for the shaded limit, `ghost` names the gap between the two readings, `draw` (`bars` or `dots`) |
| `attention` | What is past a limit or heading there. Opens the flag panel | none |
| `flow` | The steps behind one cost, as a pipe that narrows where it got worse | see below |
| `explore` | Every tracked series, one drawn large, as chart, table or CSV | none |
| `whatif` | Choices and sliders that look up an answer worked out ahead | see below |
| `bubble` | Two measures against each other, one circle per entity, with a third measure as its size. The circles move with the month | `x`, `y`, `size` (measure ids), `title` |
| `pie` | How one total splits up, and optionally a second total beside it. Click a part to filter the page | `measure`, `title`. Optional: `against` |
| `table` | A few rows of figures and a total | see below |
| `bridge` | One total walked to another, line by line | see below |
| `worklist` | Documents to act on, the sums behind each call, and a note to copy | see below |
| `abtest` | Whether an A/B result is strong enough to act on | see below |
| `runs` | Past runs, the log, and a button that really runs the rules again | none |
| `stream` | One run as a flow from the data through each rule to its alerts, then past runs and the log. Same button as `runs`. Use it with `shared_pages(agent="stream")` | none |
| `thread` | The Slack channel as the team would see it. Preview only | none |
| `sources` | What the demo is based on, from `business.yaml` | none |
| `code` | The SQL and rules behind each number | none |

Every page also has the filter bar, search (Cmd K), limits, data source, light and dark, with nothing to write.
`apps/pika/board.py` uses all of them.

Icons, for pages and steps: `agent alert arrow book budget chart check click clock close copy data download hash home
info limits moon next page pause play product search sun table tag test upload`. A new one goes in `kit/src/icons.tsx`
and in `ICONS`.

**`hero`.** The headline may name `{leader}`, the best row, or `{last}`, the worst. The sign shows the row the headline is
about, so a headline with only `{last}` puts the last row's number on it.

- `line`, optional: `{month: text}`, one short line under the headline. A month without one shows none, and it is left
  out while the page is filtered to another row, because it is not about that row.
- `go`, optional: `{"page", "label"}`, a link to the page with the detail, beside the line.

**`rank` titles.** `title={"same": "{leader} delivers the most on time"}` is enough with one way of counting. When the
measure is counted differently per reading, add one title for each reading id too: `same` is then used when the order's
top row does not depend on the reading. `{leader}` is the best row and `{last}` the worst. A title with `{last}` and no
`{leader}` puts the emphasis on the last row. `rule` shades one limit for every row, so leave it out when that rule has
`thresholds` per entity.

**`rank` bars or dots.** Bars start at zero, which is right for money and counts. When the values sit close together far
from zero (91% to 96% on time), use `draw="dots"`: the scale then fits the values. When the first reading is lower than
the last, only dots can show the gap.

**`bubble`.** For a cause and its effect: what was paid per person against how many stayed. Every month is on the same
scales, so the play button shows where each circle came from. Three to eight circles, each with its name beside it. A name
that has no free place shows when the circle is pointed at, like the three figures.

**`pie`.** For a split that is read at a glance: two to six parts, and best when one part is far larger than the rest. To
compare close values use `rank`. `measure` and `against` are plain totals (no `den`), because a rate has no parts. With
`against` the same colors are drawn a second time: 61% of the money beside 27% of the customers.

**Titles of `bubble` and `pie`.** `{"same": text}`, or one for each reading or each month. Work out a month's title in
Python when it is only true for that month. `bubble` may use `{leader}` and `{last}`, by the measure in `y`. `pie` may use
`{name}`, `{share}` and `{against}`: the picked entity, or else the board's `focus`, and its share of each total. Those are
filled in from the data, so they are right for any month and any filter.

**`focus`.** An optional key of the board itself, beside `entities`: the one the page is about. It keeps the strong color
(`data`) in `rank`, `bubble` and `pie`, and the others get steps of the color of ordinary data (`tan` to `tan-edge`) in the
order of `entities`. The same color then means the same entity in every chart.

**`whatif`.** Every answer is worked out in Python first. The browser only looks one up.

- `axes`: `{"id", "label", "control": "choice" | "slider", "options": [{"value", "label", "short"}], "default": index}`.
  `short` is the label under the chart, and `default` is a place in the list, from 0. Two axes that must differ, such as
  from and to, name each other in `swaps_with`.
- `cells`: one per combination, the last axis moving fastest: `[value, low, high, call, *more]`, or `None` when there is
  no answer. `call` is a place in `calls`, from 0. `more` is one number for each figure after the first, in the same
  flat list.
- `calls`: the possible verdicts, `{"name", "tone", "text", "note"}`. `name` is the verdict in two or three words,
  `tone` is `go`, `wait` or `stop` and picks the mark, `text` is one line on why. `note` can be left out. It is ready to
  copy and may use `{axis id}`, filled with the label of the picked option, and `{value}`, `{low}` and `{high}`, already
  formatted.
- `figures`: `{"label", "unit", "signed"}`. `signed` puts a plus or minus in front. The first one names and formats
  `value`, `low`, `high` and the chart. Each further one takes one number from `more`.
- `chart`: `{"x": axis id, "title"}`. Add `"limit"` for an answer that has to stay under a number: the part past it is
  shaded. Add `"scale": "value"` when the options are numbers with uneven steps (1,000, 2,000, 5,500): equal spacing would
  bend a straight line.
- `method`: a list of lines on how it is worked out.
- Optional: `range_label`, `empty` (what to say for a `None`, `{axis id}` allowed), `why` (a sentence that opens the
  note) and `month` (the month the answer is based on, in small print under it).

**`flow`.** For a cost that is a chain of steps multiplied together, compared with an earlier month.

- `steps`: `{"id", "label", "detail", "icon", "unit", "invert"}`, in order. Set `invert` to `True` where higher is
  worse, such as a price. The steps multiply to the cost: divide by a step without `invert`, multiply by one with it.
- `splits`: `{entity: {month: {"since", "before", "after", "cause", "steps"}}}`. The key is the later month, `since` the
  earlier one, both as in `facts`. `before` and `after` are the cost, `cause` the id of the step that did the most harm,
  or `None`, and `steps` is `{step id: [then, now]}`.
- `advice`: one sentence per step id, used after the entity's name when that step is the cause ("Meta: Fewer people
  click."). `result`: the name of the cost.
- Optional: `note`, a few words after the two months in the small line.

**`worklist`.** For documents someone has to act on: invoices, payouts, bills. The first row is open when the page loads.

- `items`: `{"name", "detail", "value", "tone", "status", "facts", "why", "note", "entity"}`, most urgent first. `name` is
  who it is about and `detail` a small line under it, and the two together differ per row. `status` is the call in one
  to three words, `tone` picks its mark (`go`, `wait` or `stop`). `facts` are the sums behind the call, as
  `{"label", "value", "unit"}`, with the result last. `why` is one or two sentences. `note` can be left out. With
  `entity`, the row follows the page's entity filter.
- `unit`: the unit of every item's `value`. Money is written in full here ($14,600).
- `trail`, optional per item: how the call was reached, one entry per document behind it:
  `{"name", "detail", "tone", "steps"}`, where each step is a `facts` entry that may also have a `note` and a `tone`. Four
  steps fill the row. With a trail on any item, the open item gets the wider side.
- Optional: `open` (which row is open at first, from 0), `trail_title`, `download` (`{"label", "name", "text"}`, a file for
  the whole list).
- Optional: `sub`, `summary` (a few totals over the list, same shape as `facts`), `note_title` and `empty` (what to say
  when the list is empty).

**`bridge`.** For a difference between two totals: asked for and paid out, the app and the bank.

- `steps`: `{"label", "value"}`, in order, four or five of them. The first and last have `"total": True`, and one in the
  middle may. The others are what is added or taken off, with the sign, and may have a `tone`. The app stops if the steps
  do not add up to a total.
- `unit`. Optional: `sub` and `note` (one or two sentences under it).

**`table`.** For a short list on the Overview that has to be read in seconds. Three figures a row fit a phone.

- `columns`: the name's heading, then one per figure. Put the figure that matters last: it is red where it is not zero.
- `rows`: `{"name", "status", "tone", "values"}`, the worst first. `status` is the call in one to three words. The total
  row is added up for you.
- `unit`. Optional: `sub` and `go` (`{"page", "label"}`, a button to the page with the detail).

**`abtest`.** For two versions of a page. `presets`: `{"name", "a", "b", "rate_a", "rate_b"}`, where `a` and `b` are
visitors and the rates are shares (0.05 is 5%). `version_label` is what the rate counts, such as "Sign up". The words on
the page say "visitors", so a trial of routes or shifts needs that word made an option first.

## Look

Everything comes from `brand:` in the demo's `config.yaml`. What is left out comes from the neutral scheme.

- Colors: the names in `NAMES` in `engine/schemes.py`, for `light` and `dark`. `mark` is the active tab and filter,
  `hot` is the tint of a picked filter and the highlight in charts, `sky` is the area behind the headline, `tan` is ordinary
  data and `tan-edge` its strongest step. Keep panels plain: white in light mode and a gray without a tint in dark mode.
- `python -m engine.schemes list` shows every tweakcn.com theme with its colors and font, and `show <name>` prints one
  as a ready block. It holds colors and type only, so keep your own `scene` and `scene_sign` lines. Text colors are
  nudged until they pass 4.5 to 1.
- The top bar, menus, search and the flag panel are glass in the color of `tile`. How clear it may be is worked out from
  `tile` and `text`, so labels can be read over anything. Everything on the page itself is solid.
- `bar`, a color: the top bar is then a solid strip across the page, for a company whose own site has one. Its words are
  black or white, whichever reads better. Menus, search and the flag panel are then solid as well.
- `headline_colors`: two colors, for the part of the headline written between stars, such as `*Call {leader}* first`.
- `heading_font` with `heading_font_query` (Google Fonts). `titles: wide` or `plain`. `card_radius`.
- `corners`: `round`, or `square` for a company that has none. Dots, slider handles and the Slack preview stay round.
- `heading_weight`: 600 unless you say otherwise. Under 500 the headline, the sign and the key figures are set larger and
  tighter, and nothing small goes below 400. Ask for the weight in `heading_font_query` too.
- `scene`: an original picture with a blank sign in it. The live number is written on the sign. A new demo starts with
  hills in its own `sky` color. Draw something from the company's world with `engine/scene.py`, and keep the script in
  the demo.
  - 25 to 7 (or set `scene_shape`), under 60 KB as webp. `scene_sign` is the blank part: left, top, width, height in
    percent.
  - Keep the left 56 percent dark, for the white headline, and the sign light, for the dark number.
  - For a company whose site is pale, draw a pale picture and set `scene_words` to `dark`: the headline is then black.
    Add `scene_dark`, the same drawing on a dark ground (`scene-dark.webp`), or dark mode opens on a bright panel.
  - The key figures cover the bottom strip, so the sign has to end above 72 percent. A phone shows only the part around
    the sign.
  - `scene_block`, a color, instead of `scene_sign`: the page draws the sign itself, as a flat block down the right edge
    (on a phone, in the bottom right corner). The picture then has no sign. Draw it to the edge all the same: the block
    covers its right 22 percent on a wide screen, and on a phone part of that shows above the block.
  - `python -m apps.<slug>.draw_scene` draws it and says what is hard to read. A test checks every demo's scene.

## Add a block

1. Look for an existing part first: `npx shadcn@latest search @magicui -q "progress"`, then `view` and `add`. The
   libraries in `components.json` are ready to use. Check the licence and add a line to `THIRD_PARTY.md`.
2. Write `src/blocks/Name.tsx` and list it in `src/blocks/index.ts`. Read filters from `useBoard()`.
3. Add the name to `BLOCKS` in `engine/bi.py`, and its must-have options to `NEEDS`.
4. `npm run check && npm test && npm run build`. A test fails if the built kit does not match its source.
5. No company name, color or word in the block: whatever differs between demos is an option.

## Motion

Motion explains a change: rows slide to their new rank, the active tab slides, the log plays in after a run. Tiles
arrive once when a page opens. A pressed button shrinks a little at once. Nothing is tied to scrolling and numbers never
count up. With reduced motion nothing moves, and changes of color stay so a click is still seen.
