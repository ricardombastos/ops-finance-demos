import { AnimatePresence, motion } from "motion/react"
import { dayName, fmt, monthName, shortLabel } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block } from "../types"
import { Head, Mark, SPRING, Tile } from "../ui"

const MOST = 4

export function Attention({ block, order }: { block: Block; order: number }) {
  const { run, view, set, still } = useBoard()
  const flags = run.flags.filter((flag) => !view.entity || flag.entity === view.entity)
  const past = flags.filter((flag) => flag.kind === "now").length
  const shown = flags.slice(0, MOST)
  const title = !flags.length ? "Nothing needs attention" : [past && `${past} past a limit`, flags.length - past && `${flags.length - past} on the way`].filter(Boolean).join(", ")
  return (
    <Tile span={block.span} order={order}>
      <Head title={title} sub={`${run.checked} series checked, ${monthName(run.month)} data`} />
      <div className="k-flags">
        <AnimatePresence initial={false} mode="popLayout">
          {shown.map((flag) => (
            <motion.button key={`${flag.series}`} type="button" layout={still ? false : "position"} initial={still ? false : { opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0 }} transition={still ? { duration: 0 } : SPRING} onClick={() => set({ flag: flag.id })}>
              <Mark status={flag.kind} />
              <span className="what"><b>{flag.entity}</b><small>{shortLabel(flag.label)}</small></span>
              <span className="much"><b>{fmt(flag.actual, flag.unit)}</b>
                <small>{flag.kind === "now" ? `${flag.op === ">" ? "limit" : "floor"} ${fmt(flag.limit, flag.unit)}` : `${fmt(flag.limit, flag.unit)} by ${dayName(flag.expected!)}`}</small></span>
              <Icon name="next" />
            </motion.button>
          ))}
        </AnimatePresence>
        {flags.length > shown.length && <button type="button" className="more" onClick={() => set({ page: "agent" })}><span />{flags.length - shown.length} more in Agent<span /><Icon name="next" /></button>}
        {!flags.length && <p className="k-empty"><Mark status="ok" /> {view.entity ? `${view.entity} is` : "Every series is"} within its limits.</p>}
      </div>
    </Tile>
  )
}
