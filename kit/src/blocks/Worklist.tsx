import { useRef, useState } from "react"
import { fmt, money } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Unit } from "../types"
import { Button, Head, save, Tile } from "../ui"

type Tone = "go" | "wait" | "stop"
interface Figure { label: string; value: number; unit: Unit }
interface Step extends Figure { note?: string; tone?: Tone }
interface Trail { name: string; detail: string; tone: Tone; steps: Step[] }
interface Item { name: string; detail: string; value: number; tone: Tone; status: string; facts: Figure[]; trail?: Trail[]; why: string; note?: string; entity?: string }

const MARK = { go: ["check", "ok"], wait: ["clock", "forecast"], stop: ["alert", "now"] } as const
/** One row of a list is one real document, so its money is written out in full. */
const exact = (value: number, unit: Unit) => (unit === "usd" ? money(value) : fmt(value, unit))

/** Things to act on, most urgent first, and for the picked one the sums behind the call and a note to copy. */
export function Worklist({ block, order }: { block: Block; order: number }) {
  const { view, still } = useBoard()
  const [at, setAt] = useState<number>(block.open ?? 0)
  const [copied, setCopied] = useState("")
  const side = useRef<HTMLDivElement>(null)
  const items = (block.items as Item[]).filter((item) => !view.entity || !item.entity || item.entity === view.entity)
  const item = items[Math.min(at, items.length - 1)]
  const traced = items.some((each) => each.trail) // the steps need the room
  const pick = (index: number) => {
    setAt(index)
    if (matchMedia("(max-width: 960px)").matches) side.current?.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" })
  }
  return (
    <>
      <Tile span={!item ? 12 : traced ? 5 : 7} order={order}>
        <Head title={block.title} sub={block.sub}>
          {block.download && item && <Button icon="download" onClick={() => save(block.download.name, block.download.text)}>{block.download.label}</Button>}
        </Head>
        {block.summary && <dl className="k-facts wide k-work-sum">{(block.summary as Figure[]).map((figure) => <div key={figure.label}><dt>{figure.label}</dt><dd>{exact(figure.value, figure.unit)}</dd></div>)}</dl>}
        <div className="k-work">
          {items.map((each, index) => (
            <button key={`${each.name} ${each.detail}`} type="button" aria-pressed={each === item} onClick={() => pick(index)}>
              <span className={`k-mark ${MARK[each.tone][1]}`}><Icon name={MARK[each.tone][0]} /></span>
              <span className="what"><b>{each.name}</b><small>{each.detail}</small></span>
              <span className="much"><b>{exact(each.value, block.unit)}</b><small>{each.status}</small></span>
            </button>
          ))}
        </div>
        {!item && <p className="k-empty">{block.empty ?? "Nothing on this list."}</p>}
      </Tile>
      {item && (
        <div className={`${traced ? "k-span-7" : "k-span-5"} k-work-side`} ref={side}>
          <Tile order={order + 1}>
            <Head title={`${item.status}: ${item.name}`} sub={item.detail} />
            {item.trail && (
              <section className="k-trail" aria-label={block.trail_title ?? "Step by step"}>
                {item.trail.map((row) => (
                  <div key={`${row.name} ${row.detail}`}>
                    <h3><span className={`k-mark ${MARK[row.tone][1]}`}><Icon name={MARK[row.tone][0]} /></span>{row.name}<small>{row.detail}</small></h3>
                    <ol>{row.steps.map((step) => <li key={step.label} className={step.tone ?? "go"}><span>{step.label}</span><b>{exact(step.value, step.unit)}</b>{step.note && <small>{step.note}</small>}</li>)}</ol>
                  </div>
                ))}
              </section>
            )}
            <dl className="k-sum">{item.facts.map((line) => <div key={line.label}><dt>{line.label}</dt><dd>{exact(line.value, line.unit)}</dd></div>)}</dl>
            <p className="k-prose">{item.why}</p>
            {item.note && (
              <div className="k-work-note">
                <header><h3>{block.note_title ?? "Note to copy"}</h3>
                  <Button icon={copied === item.note ? "check" : "copy"} onClick={() => { navigator.clipboard?.writeText(item.note!); setCopied(item.note!) }}>{copied === item.note ? "Copied" : "Copy"}</Button></header>
                <p className="k-prose">{item.note}</p>
              </div>
            )}
          </Tile>
        </div>
      )}
    </>
  )
}
