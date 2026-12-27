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

## The model

- `facts`: one row per month and entity, with plain counts and money. Never a rate. The browser adds them up, so a
  filter can never average an average.
- `measures`: `{"id", "label", "unit", "num": {reading: field}, "den": {reading: field}, "good": "up" | "down"}`.
  Leave out `den` for a plain total. `good` sets the sort and which changes are red.
- `unit`, the same words here and in `rules.yaml`: `pct` 0.915 reads 91.5%, `ratio` 0.42x, `usd` $81.1K, `price` $3.68,
  `count` 1,359, `rate` 10.7, `days` 12 days, `weeks` 3 weeks. A change in `pct` is shown in points.
- `readings`: the ways of counting. One entry means no switch. With two, put the raw one first and the corrected one last.
- `entities`, `entity_label`: who is compared, and the word for it ("Channel", "Team").
- `pages`: `board_page(key, title, icon, *blocks)`. `*shared_pages()` adds Explore, Agent and How it works.

## Blocks

`block(kind, span, **options)`. A row is 12 wide: one full block, or 7 and 5. A wrong or missing option stops the app
with a message that names it, and says what it could have been.

| Block | Shows | Options |
| --- | --- | --- |
| `hero` | The answer in one line on the scene, and the key figures | `measure`, `measures` (3 or 4 ids), `headline` per reading with `{leader}`, `board` (`{"label"}`) |
| `rank` | One measure by entity, best first. Click a row to filter the page | `measure`, `title`, `rule` for the shaded limit, `ghost` names what is counted twice, `draw` (`bars` or `dots`) |
| `attention` | What is past a limit or heading there. Opens the flag panel | none |
| `flow` | The steps behind one cost, as a pipe that narrows where it got worse | `steps`, `splits`, `advice`, `result`, `note` |
| `explore` | Every tracked series, one drawn large, as chart, table or CSV | none |
| `whatif` | Choices and sliders that look up an answer worked out ahead | see below |
| `abtest` | Whether an A/B result is strong enough to act on | `presets`, `version_label` |
| `runs` | Past runs, the log, and a button that really runs the rules again | none |
| `thread` | The Slack channel as the team would see it. Preview only | none |
| `sources` | What the demo is based on, from `business.yaml` | none |
| `code` | The SQL and rules behind each number | none |

Every page also has the filter bar, search (Cmd K), limits, data source, light and dark, with nothing to write.
`apps/pika/board.py` uses all of them.

**`rank` titles.** `same` is used when the leader is the same in every reading. When a measure is counted differently per
reading, add one title for each reading too. `{leader}` is the best row and `{last}` the worst. A title with `{last}` and
no `{leader}` puts the emphasis on the last row.

**`rank` bars or dots.** Bars start at zero, which is right for money and counts. When the values sit close together
far from zero (91% to 96% on time), use `draw="dots"`: the scale then fits the values.

**`whatif`.** Every answer is worked out in Python first. The browser only looks one up.

- `axes`: `{"id", "label", "control": "choice" | "slider", "options": [{"value", "label", "short"}], "default": index}`.
  `short` is the label under the chart. Two axes that must differ, such as from and to, name each other in `swaps_with`.
- `cells`: one per combination, the last axis moving fastest: `[value, low, high, call, *more]`, or `None` when there is no
  answer. `call` is a place in `calls`. `more` has one number for each figure after the first.
- `calls`: `{"title", "why", "icon", "note"}`. The note is ready to copy and may use any axis id, `{value}`, `{low}` and `{high}`.
- `figures`: `{"label", "unit", "signed"}`. `chart`: `{"x": axis id, "title"}`. `method`: a few lines on how it is worked out.
- Optional: `range_label`, `empty` (what to say for a `None`, axis ids allowed), `month`, `why`.

## Look

Everything comes from `brand:` in the demo's `config.yaml`. What is left out comes from the neutral scheme.

- Colors: the names in `NAMES` in `engine/schemes.py`, for `light` and `dark`. `mark` is the active tab and filter,
  `hot` is the tint of a picked filter and the highlight in charts, `sky` is the area behind the white headline.
- `python -m engine.schemes list` shows every tweakcn.com theme with its colors and font, and `show <name>` prints one as
  a ready block. Text colors are nudged until they pass 4.5 to 1.
- The top bar, menus, search and the flag panel are glass in the color of `tile`. How clear it may be is worked out from
  `tile` and `text`, so labels can be read over anything. Everything on the page itself is solid.
- `heading_font` with `heading_font_query` (Google Fonts). `titles: wide` or `plain`. `card_radius`.
- `scene`: an original picture with a blank sign in it. The live number is written on the sign. A new demo starts with hills
  in its own `sky` color. Draw something from the company's world with `engine/scene.py`, and keep the script in the demo.
  - 25 to 7 (or set `scene_shape`), under 60 KB as webp. `scene_sign` is the blank part: left, top, width, height in percent.
  - Keep the left 56 percent dark, for the white headline, and the sign light, for the dark number.
  - The bottom quarter sits under the key figures, and a phone shows only the part around the sign.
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
