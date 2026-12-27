import type { CSSProperties } from "react"
import { motion } from "motion/react"
import { Spark } from "../charts/Spark"
import { fmt, money, monthName, signedPct } from "../format"
import { fill, measure, pick, ranked } from "../measures"
import { useBoard } from "../state"
import type { Block } from "../types"

/** The answer in one line with the key figures under it. The company's scene has a blank sign in it, and the live number goes there.
 * Without a scene the number gets a card of its own. */
export function Hero({ block }: { block: Block }) {
  const { model, view, month, still } = useBoard()
  const main = model.measures.find((item) => item.id === block.measure)!
  const order = ranked(model, main, month, view.reading)
  const focus = view.entity ? order.find((row) => row.entity === view.entity)! : order[0]
  const place = order.indexOf(focus) + 1
  const words = view.entity && place > 1 ? `${focus.entity} ranks ${place} of ${order.length}` : fill(block.headline[view.reading], { leader: focus.entity })
  const at = model.months.indexOf(month)
  const before = at > 0 ? model.months[at - 1] : null
  return (
    <section className="k-hero">
      <div className={`k-scene ${model.theme.scene ? "" : "plain"}`} aria-hidden>
        {model.theme.scene && <img src={model.theme.scene} alt="" />}
        <div className="k-billboard">
          {/* The old answer is gone before the new one shows: two numbers on one board read as neither. */}
          <motion.div key={focus.entity} initial={still ? false : { opacity: 0, y: "14%" }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, ease: "easeOut" }}>
            <span>{focus.entity}</span><b style={{ "--chars": fmt(focus.value, main.unit).length } as CSSProperties}>{fmt(focus.value, main.unit)}</b><span>{block.board.label}, {monthName(month)}</span>
          </motion.div>
        </div>
      </div>
      <div className="k-hero-text k-wrap">
        <p>{[model.app.badge, model.app.fictional].filter(Boolean).join(" · ")}</p>
        <h1>{words}</h1>
      </div>
      <div className="k-wrap k-hero-figures">
        <dl className="k-figures" style={{ "--n": block.measures.length } as CSSProperties}>
          {block.measures.map((id: string) => {
            const item = model.measures.find((each) => each.id === id)!
            const value = (day: string) => measure(pick(model, day, view.entity), item, view.reading)
            const now = value(month)
            const change = before ? now / value(before) - 1 : null
            const better = change === null || !item.good ? "" : change > 0 === (item.good === "up") ? "better" : "worse"
            const steady = change !== null && Math.abs(change) < 0.01
            return (
              <div key={id}>
                <dt>{item.label}</dt>
                <dd>{item.unit === "usd" && now < 1000 ? money(now) : fmt(now, item.unit)}</dd>
                <dd className="k-figure-foot">
                  <span className={steady ? "" : better}>{change === null ? "" : steady ? "Steady" : signedPct(change, 1)}{before && <i> vs {monthName(before)}</i>}</span>
                  <Spark values={model.months.slice(0, at + 1).map(value)} />
                </dd>
              </div>
            )
          })}
        </dl>
      </div>
    </section>
  )
}
