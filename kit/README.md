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
- `readings`: the ways of counting. One entry means no switch. With two, put the raw one first and the corrected one last.
- `entities`, `entity_label`: who is compared, and the word for it ("Channel", "Team").
- `pages`: `board_page(key, title, icon, *blocks)`. `*shared_pages()` adds Explore, Agent and How it works.

## Blocks

`block(kind, span, **options)`. A row is 12 wide. A missing option raises an error that names it.

| Block | Shows | Options |
| --- | --- | --- |
| `hero` | The answer in one line on the scene, and the key figures | `measure`, `measures` (3 or 4 ids), `headline` per reading with `{leader}`, `board` (`{"label"}`) |
| `rank` | One measure by entity, best first. Click a row to filter the page | `measure`, `title` (`same`, or one per reading), `rule` for the shaded limit, `ghost` names what is counted twice |
| `attention` | What is past a limit or heading there. Opens the flag panel | none |
| `flow` | The steps behind one cost, as a pipe that narrows where it got worse | `steps`, `splits`, `advice`, `result`, `note` |
| `explore` | Every tracked series, one drawn large, as chart, table or CSV | none |
| `whatif` | Choices and sliders that look up an answer worked out ahead | `axes`, `cells`, `calls`, `figures`, `chart`, `method`, `month`, `why` |
| `abtest` | Whether an A/B result is strong enough to act on | `presets`, `version_label` |
| `runs` | Past runs, the log, and a button that really runs the rules again | none |
| `thread` | The Slack channel as the team would see it. Preview only | none |
| `sources` | What the demo is based on, from `business.yaml` | none |
| `code` | The SQL and rules behind each number | none |

Every page also has the filter bar, search (Cmd K), limits, data source, light and dark, with nothing to write.
`apps/pika/board.py` uses all of them.

## Look

Everything comes from `brand:` in the demo's `config.yaml`. What is left out comes from the neutral scheme.

- Colors: the names in `NAMES` in `engine/schemes.py`, for `light` and `dark`. `mark` is the active tab and filter,
  `hot` is the highlight in charts, `nav` is the bar and the area behind the headline.
- `python -m engine.schemes list` and `show <name>` turn any tweakcn.com theme into a ready block. Text colors are
  nudged until they pass 4.5 to 1.
- `heading_font` with `heading_font_query` (Google Fonts). `titles: wide` or `plain`. `card_radius`.
- `scene`: an original picture, 25:7, under 60 KB as webp, with a blank sign in it. `scene_sign` says where the sign is
  (left, top, width, height in percent) and the live number is written there. Without a scene the number gets a card.

## Add a block

1. Look for an existing part first: `npx shadcn@latest search @magicui -q "progress"`, then `view` and `add`. The
   libraries in `components.json` are ready to use. Check the licence and add a line to `THIRD_PARTY.md`.
2. Write `src/blocks/Name.tsx` and list it in `src/blocks/index.ts`. Read filters from `useBoard()`.
3. Add the name to `BLOCKS` in `engine/bi.py`, and its must-have options to `NEEDS`.
4. `npm run check && npm test && npm run build`. A test fails if the built kit does not match its source.

## Motion

Motion explains a change: rows slide to their new rank, the active tab slides, the log plays in after a run. Tiles
arrive once when a page opens. Nothing is tied to scrolling, numbers never count up, and reduced motion turns it all off.
