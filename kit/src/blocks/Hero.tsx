import type { CSSProperties } from "react"
import { motion } from "motion/react"
import { Spark } from "../charts/Spark"
import { change, fmt, money, monthName, whole } from "../format"
import { Icon } from "../icons"
import { fill, measure, pick, ranked, subject } from "../measures"
import { useBoard } from "../state"
import type { Block } from "../types"

/** The answer in one line with the key figures under it. The company's scene has a blank sign in it, and the live number goes there.
 * Without a scene the number gets a card of its own. */
export function Hero({ block }: { block: Block }) {
  const { model, view, month, still, set, dark } = useBoard()
  const picture = (dark && model.theme.scene_dark) || model.theme.scene
  const main = model.measures.find((item) => item.id === block.measure)!
  const order = ranked(model, main, month, view.reading)
  const headline: string = block.headline[view.reading]
  const about = order[subject(headline, order.length)]
  const focus = view.entity ? order.find((row) => row.entity === view.entity)! : about
  const asked = focus === about // another row is picked: the headline and its line are not about that one
  const words = asked ? fill(headline, { leader: whole(order[0].entity), last: whole(order[order.length - 1].entity) }) : `${focus.entity} ranks ${order.indexOf(focus) + 1} of ${order.length}`
  const line: string | undefined = asked ? block.line?.[month] : undefined
  const at = model.months.indexOf(month)
  const before = at > 0 ? model.months[at - 1] : null
  return (
    <section className={`k-hero ${line || block.go ? "lined" : ""}`}>
      <div className={`k-scene ${model.theme.block ? "block" : picture ? "" : "plain"}`} aria-hidden>
        {picture && <img src={picture} alt="" />}
        <div className="k-billboard">
          {/* The old answer is gone before the new one shows: two numbers on one board read as neither. */}
          <motion.div key={focus.entity} initial={still ? false : { opacity: 0, y: "14%" }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, ease: "easeOut" }}>
            <span>{focus.entity}</span><b style={{ "--chars": fmt(focus.value, main.unit).length } as CSSProperties}>{fmt(focus.value, main.unit)}</b><span>{block.board.label}, {monthName(month)}</span>
          </motion.div>
        </div>
      </div>
      <div className="k-hero-text k-wrap">
        <p>{[model.app.badge, model.app.fictional].filter(Boolean).join(" · ")}</p>
        <h1>{words.split("*").map((part, index) => (index % 2 ? <em key={index}>{part}</em> : part))}</h1>
        {(line || block.go) && (
          <p className="k-hero-line">
            {line && <span>{line}</span>}
            {block.go && <button type="button" onClick={() => set({ page: block.go.page })}>{block.go.label}<Icon name="next" /></button>}
          </p>
        )}
      </div>
      <div className="k-wrap k-hero-figures">
        <dl className="k-figures" style={{ "--n": block.measures.length } as CSSProperties}>
          {block.measures.map((id: string) => {
            const item = model.measures.find((each) => each.id === id)!
            const value = (day: string) => measure(pick(model, day, view.entity), item, view.reading)
            const now = value(month)
            const moved = before ? change(value(before), now, item.unit) : null
            const tone = !moved || moved.steady || !item.good ? "" : moved.up === (item.good === "up") ? "better" : "worse"
            return (
              <div key={id}>
                <dt>{item.label}</dt>
                <dd>{item.unit === "usd" && now < 1000 ? money(now) : fmt(now, item.unit)}</dd>
                <dd className="k-figure-foot">
                  <span className={tone}>{moved?.text}{before && <i> vs {monthName(before)}</i>}</span>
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
