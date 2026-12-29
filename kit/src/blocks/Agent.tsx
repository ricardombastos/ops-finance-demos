import { useEffect, useState } from "react"
import { motion } from "motion/react"
import { dayName, shortLabel } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Flag } from "../types"
import { Button, Head, Tile } from "../ui"

export const STEP: Record<string, string> = { Load: "data", Check: "search", Flag: "alert", Explain: "book", Draft: "copy", Hold: "pause" }

/** One square per flag, one column per run, so a new problem is a new square. */
export function Runs({ block, order }: { block: Block; order: number }) {
  const { model, view, set, run, send, still } = useBoard()
  const [asked, setAsked] = useState(false)
  const [key, setKey] = useState(0)
  const top = Math.max(...model.runs.map((item) => item.flags.length), 1)
  useEffect(() => {
    if (asked) { setAsked(false); setKey((old) => old + 1) }
    // A fresh log means the run came back.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [model.log])
  return (
    <Tile span={block.span} order={order}>
      <Head title={run.new.length ? `${run.new.length} new on ${dayName(run.date)}` : `Nothing new on ${dayName(run.date)}`} sub={run.new.join(", ") || `${run.flags.length} still open`}>
        <Button kind="primary" icon="play" disabled={asked} onClick={() => { setAsked(true); set({ run: model.runs.length - 1 }); send("run", Date.now()) }}>{asked ? "Running" : "Run now"}</Button>
      </Head>
      <div className="k-runs" style={{ gridTemplateColumns: `repeat(${model.runs.length}, minmax(0, 1fr))` }}>
        {model.runs.map((item, index) => (
          <button key={item.date} type="button" aria-pressed={index === view.run} onClick={() => set({ run: index })} aria-label={`${dayName(item.date)}: ${item.flags.length} flags`}>
            <span style={{ height: top * 18 }}>{item.flags.map((flag) => <i key={flag.series} className={flag.kind} title={`${flag.entity}, ${shortLabel(flag.label)}`} />)}</span>
            <small>{dayName(item.date)}</small>
          </button>
        ))}
      </div>
      <p className="k-key both"><i className="now" />Past limit<i className="forecast" />At this rate</p>
      <ol className="k-log" key={key}>
        {model.log.map(([step, text], index) => (
          <motion.li key={`${step}${index}`} initial={still || !key ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.14, duration: 0.2 }}>
            <Icon name={STEP[step] ?? "info"} /><b>{step}</b><span>{text}</span>
          </motion.li>
        ))}
      </ol>
    </Tile>
  )
}
const parts = (text: string) => text.split(/(\*[^*]+\*|_[^_]+_|\n)/g).map((part, index) =>
  part === "\n" ? <br key={index} /> : part.startsWith("*") && part.length > 2 ? <b key={index}>{part.slice(1, -1)}</b> : part.startsWith("_") && part.endsWith("_") && part.length > 2 ? <i key={index}>{part.slice(1, -1)}</i> : part)

export function SlackMessage({ flag }: { flag: Flag }) {
  const { model, slack, answer } = useBoard()
  const [header, section, context, actions] = flag.slack.blocks
  const done = slack[flag.id]
  const words: Record<string, string> = { approve: `Approved. ${flag.owner} would be told.`, reassign: "Reassigned to the next owner.", snooze: "Snoozed for 7 days." }
  return (
    <div className="k-msg">
      <div className="face">{model.app.bot.split(" ").slice(0, 2).map((word) => word[0]).join("").toUpperCase()}</div>
      <div>
        <p className="who"><b>{model.app.bot}</b><em>APP</em><time>9:00 AM</time></p>
        <h4>{header.text.text}</h4>
        <p>{parts(section.text.text)}</p>
        <div className="fields">{section.fields.map((field: any) => { const [name, value] = field.text.split("\n"); return <div key={name}><b>{name.replace(/\*/g, "")}</b>{value}</div> })}</div>
        <small>{context.elements[0].text}</small>
        <div className="actions">{done ? <><span>{done}</span><button type="button" onClick={() => answer(flag.id, null)}>Undo</button></> : actions.elements.map((item: any) => <button type="button" key={item.action_id} className={item.style ?? ""} onClick={() => answer(flag.id, words[item.action_id])}>{item.text.text}</button>)}</div>
      </div>
    </div>
  )
}
export function Thread({ block, order }: { block: Block; order: number }) {
  const { model, run } = useBoard()
  return (
    <Tile span={block.span} order={order} bare>
      <div className="k-slack">
        <header><b>{model.app.channel}</b><small>{run.flags.length} from the {dayName(run.date)} run</small></header>
        <nav><span className="on">Messages</span><span>Canvas</span><span>Files</span></nav>
        <div className="day"><span>{dayName(run.date)}</span></div>
        {run.flags.map((flag) => <SlackMessage key={flag.id} flag={flag} />)}
        {!run.flags.length && <p className="none">No flags this run.</p>}
        <footer><span>Message {model.app.channel}</span><span>Preview only. Nothing is sent.</span></footer>
      </div>
    </Tile>
  )
}
