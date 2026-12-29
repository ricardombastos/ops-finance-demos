import { useEffect, useState } from "react"
import { AnimatePresence, motion } from "motion/react"
import { useWidth } from "../charts/useWidth"
import { dayName, fmt, shortLabel } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Flag } from "../types"
import { Button, Head, Mark, SPRING, Tile } from "../ui"
import { STEP } from "./Agent"

const ROW = 60 // one alert
const NARROW = 780 // under this the columns stack and the ribbons go
const THICK = 2.5 // of a ribbon, for each series in it

const says = (flag: Flag) => (flag.kind === "now"
  ? `${fmt(flag.actual, flag.unit)}, ${flag.op === ">" ? "limit" : "floor"} ${fmt(flag.limit, flag.unit)}`
  : `${fmt(flag.actual, flag.unit)}, reaches ${fmt(flag.limit, flag.unit)} by ${dayName(flag.expected!)}`)
const curve = (x: number, y: number, to: number, end: number) => `M${x} ${y}C${(x + to) / 2} ${y} ${(x + to) / 2} ${end} ${to} ${end}`

interface Row { id: string; label: string; checked: number; flags: Flag[] }
interface Ribbon { id: string; tone: string; count: number; d: string; late: number }

/** Every tracked series is one strand: it leaves the data, goes through its rule and ends in an alert or within its limit. */
function ribbons(rows: Row[], width: number) {
  const total = rows.reduce((sum, row) => sum + row.checked, 0)
  const alerts = rows.flatMap((row) => row.flags)
  const calm = total - alerts.length
  const ends = alerts.length + (calm > 0 ? 1 : 0)
  const high = Math.max(rows.length, ends) * ROW
  const step = high / Math.max(rows.length, 1)
  const place = (index: number) => high / 2 + (index - (ends - 1) / 2) * ROW
  const right = width - 330 - 8
  const out: Ribbon[] = []
  let left = high / 2 - (total * THICK) / 2, okay = place(ends - 1) - (calm * THICK) / 2, alert = 0
  rows.forEach((row, index) => {
    const middle = step * (index + 0.5), size = row.checked * THICK, quiet = row.checked - row.flags.length
    out.push({ id: `in ${row.id}`, tone: "", count: row.checked, late: 0, d: curve(112, left + size / 2, 220, middle) })
    left += size
    let top = middle - size / 2
    for (const flag of row.flags) {
      out.push({ id: flag.series, tone: flag.kind, count: 1, late: 0.35, d: curve(446, top + THICK / 2, right, place(alert)) })
      top += THICK
      alert += 1
    }
    if (quiet > 0) {
      out.push({ id: `ok ${row.id}`, tone: "", count: quiet, late: 0.35, d: curve(446, top + (quiet * THICK) / 2, right, okay + (quiet * THICK) / 2) })
      okay += quiet * THICK
    }
  })
  return { high, step, place, alerts, calm, total, out: out.sort((one, two) => Number(!!one.tone) - Number(!!two.tone)) }
}

/** One run, left to right: the data, the rules it went through, and the alerts that came out. */
export function Stream({ order }: { block: Block; order: number }) {
  const { model, view, set, run, send, still } = useBoard()
  const [asked, setAsked] = useState(false)
  const [turn, setTurn] = useState(0)
  const [ref, width] = useWidth<HTMLDivElement>()
  useEffect(() => {
    if (asked) { setAsked(false); setTurn((old) => old + 1) }
    // A fresh log means the run came back.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [model.log])

  const rows: Row[] = model.rules.map((rule) => ({ id: rule.id, label: shortLabel(rule.label), flags: run.flags.filter((flag) => flag.rule === rule.id), checked: model.series.filter((item) => item.rule === rule.id).length }))
  const wide = width >= NARROW
  const flow = ribbons(rows, width)
  const move = still ? { duration: 0 } : { ...SPRING, stiffness: 170, damping: 26 }
  const fresh = (flag: Flag) => run.new.some((name) => name.startsWith(`${flag.entity} · `) && name.endsWith(flag.label))
  const alertRow = (flag: Flag) => (
    <button key={flag.id} type="button" onClick={() => set({ flag: flag.id })}>
      <Mark status={flag.kind} /><span><b>{flag.entity}{fresh(flag) && <em>New</em>}</b><small>{says(flag)}</small></span><Icon name="next" />
    </button>
  )
  const total = run.flags.length
  const news = run.new.length
  return (
    <>
      <Tile span={12} order={order}>
        <Head title={total ? `${total} ${total === 1 ? "alert" : "alerts"} on ${dayName(run.date)}${news ? `, ${news} new` : ""}` : `Nothing to flag on ${dayName(run.date)}`}>
          <Button kind="primary" icon="play" disabled={asked} onClick={() => { setAsked(true); set({ run: model.runs.length - 1 }); send("run", Date.now()) }}>{asked ? "Running" : "Run now"}</Button>
        </Head>
        <div className={`k-stream ${wide ? "wide" : ""} ${asked ? "busy" : ""}`} ref={ref} style={wide ? { height: flow.high } : undefined}>
          {wide && (
            <svg className="lines" key={turn} style={{ width, height: flow.high }} aria-hidden="true">
              {flow.out.map((item) => <motion.path key={item.id} className={item.tone} strokeWidth={item.count * THICK} initial={still ? false : { d: item.d, opacity: 0 }} animate={{ d: item.d, opacity: 1 }} transition={move} />)}
              {!still && flow.out.map((item) => <path key={`${item.id} ${run.date}`} className={`light ${item.tone}`} d={item.d} pathLength={1} style={{ animationDelay: `${item.late}s` }} />)}
            </svg>
          )}
          <div className="source"><Icon name="data" /><b>{flow.total} checks</b><small>{model.tables.length} tables</small></div>
          {wide ? (
            <>
              <ul className="rules" style={{ gridAutoRows: flow.step }}>{rows.map((row) => <li key={row.id}><b>{row.label}</b><small>{row.checked} checked</small></li>)}</ul>
              <div className="out">
                <AnimatePresence initial={false}>
                  {flow.alerts.map((flag, index) => <motion.div key={flag.series} initial={{ opacity: 0, y: flow.place(index) - ROW / 2 }} animate={{ opacity: 1, y: flow.place(index) - ROW / 2 }} exit={{ opacity: 0 }} transition={move}>{alertRow(flag)}</motion.div>)}
                  {flow.calm > 0 && <motion.div key="calm" initial={false} animate={{ y: flow.place(flow.alerts.length) - ROW / 2 }} transition={move}><p><Mark status="ok" />{flow.calm} within limits</p></motion.div>}
                </AnimatePresence>
              </div>
            </>
          ) : (
            <ol>
              {rows.map((row) => (
                <li key={row.id}>
                  <div className="rule"><b>{row.label}</b><small>{row.checked} checked</small></div>
                  <div className="out">{row.flags.map(alertRow)}{!row.flags.length && <p><Mark status="ok" />All within limits</p>}</div>
                </li>
              ))}
            </ol>
          )}
        </div>
        <div className="k-stops" role="group" aria-label="Past runs">
          {model.runs.map((item, index) => (
            <button key={item.date} type="button" aria-pressed={index === view.run} aria-label={`${dayName(item.date)}: ${item.flags.length} alerts`} onClick={() => set({ run: index })}>
              <span>
                {index === view.run && <motion.i className="ring" layoutId="k-stop" transition={still ? { duration: 0 } : SPRING} />}
                <em className={item.flags.some((flag) => flag.kind === "now") ? "now" : item.flags.length ? "forecast" : ""}>{item.flags.length || ""}</em>
              </span>
              <small>{dayName(item.date)}</small>
            </button>
          ))}
        </div>
      </Tile>
      <Tile span={5} order={order + 1} className="k-start">
        <Head title="What the last run did" />
        <ol className="k-log plain" key={turn}>
          {model.log.filter(([step]) => step !== "Flag").map(([step, text], index) => (
            <motion.li key={step + index} initial={still || !turn ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.14, duration: 0.2 }}>
              <Icon name={STEP[step] ?? "info"} /><b>{step}</b><span>{text}</span>
            </motion.li>
          ))}
        </ol>
      </Tile>
    </>
  )
}
