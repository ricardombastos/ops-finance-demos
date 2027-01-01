import { motion } from "motion/react"
import { fmt, monthName } from "../format"
import { fill, guarded, measure, pick, ranked, spread, subject } from "../measures"
import { useBoard } from "../state"
import type { Block } from "../types"
import { Head, SPRING, Tile } from "../ui"

/** Who leads, and whether that is still true once the counting is fixed. Rows move to their new place. */
export function Rank({ block, order }: { block: Block; order: number }) {
  const { model, view, set, month, still, dark } = useBoard()
  const shades = model.focus ? model.shades[dark ? "dark" : "light"] : null // one color per entity, if the page is about one of them
  const item = model.measures.find((each) => each.id === block.measure)!
  const rule = model.rules.find((each) => each.id === block.rule)
  const raw = model.readings[0].id
  const fixed = model.readings[model.readings.length - 1].id
  const rows = ranked(model, item, month, view.reading)
  const leaders = { [raw]: ranked(model, item, month, raw)[0].entity, [fixed]: ranked(model, item, month, fixed)[0].entity }
  const title: string = leaders[raw] === leaders[fixed] ? block.title.same : block.title[view.reading]
  const point = subject(title, rows.length)
  const dots = block.draw === "dots"
  // One scale for every month and both readings, so a longer bar always means more.
  const every = model.runs.flatMap((run) => model.entities.flatMap((entity) => [raw, fixed].map((reading) => measure(pick(model, run.month, entity), item, reading))))
  const bars = guarded(every, rule)
  const { from: start, to: end, zone: [from, to] } = dots ? spread(every, rule) : { from: 0, to: bars.top, zone: [bars.from, bars.to] }
  const place = (value: number) => `${((value - start) / (end - start)) * 100}%`
  const share = (size: number) => `${(Math.max(size, 0) / (end - start)) * 100}%`
  const move = still ? { duration: 0 } : SPRING
  // Bars can only show what is counted too much. Dots also show what is still missing.
  const gap = model.entities.some((entity) => {
    const extra = measure(pick(model, month, entity), item, raw) - measure(pick(model, month, entity), item, fixed)
    return extra > 1e-9 || (dots && extra < -1e-9)
  })
  return (
    <Tile span={block.span} order={order}>
      <Head title={fill(title, { leader: rows[0].entity, last: rows[rows.length - 1].entity })} sub={`${item.label}, ${monthName(month)}`}>
        {view.reading === raw && gap && <span className="k-key"><i className="ghost" />{block.ghost}</span>}
      </Head>
      <div className="k-rank">
        {rule && <div className={`k-rank-zone ${rule.op === "<" ? "floor" : "ceiling"}`} aria-hidden><div style={{ left: place(from), width: share(to - from) }}><span>{rule.op === "<" ? "Floor" : "Limit"} {fmt(rule.limit, rule.unit)}</span></div></div>}
        {rows.map((row, index) => {
          const right = measure(pick(model, month, row.entity), item, fixed)
          const solid = Math.min(row.value, right)
          const off = view.entity && view.entity !== row.entity
          return (
            <motion.button key={row.entity} type="button" layout={still ? false : "position"} transition={move} className={`${index === point ? "lead" : ""} ${off ? "off" : ""}`}
              aria-pressed={view.entity === row.entity} onClick={() => set({ entity: view.entity === row.entity ? null : row.entity })}>
              <span className="name" title={row.entity}>{row.entity}</span>
              {dots ? (
                <span className="track dots">
                  <motion.i className="ghost" initial={false} animate={{ left: place(solid), width: share(Math.abs(row.value - right)) }} transition={move} />
                  <motion.i className="dot" initial={false} animate={{ left: place(row.value) }} transition={move} />
                </span>
              ) : (
                <span className="track">
                  <motion.i className="solid" initial={false} animate={{ width: share(solid) }} transition={move} style={shades ? { background: shades[row.entity][0] } : undefined} />
                  <motion.i className="ghost" initial={false} animate={{ width: share(row.value - solid) }} transition={move} />
                </span>
              )}
              <b>{fmt(row.value, item.unit)}</b>
            </motion.button>
          )
        })}
      </div>
    </Tile>
  )
}
