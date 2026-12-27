import { useRef, useState } from "react"
import { fmt, money } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Unit } from "../types"
import { Button, Head, Tile } from "../ui"

interface Figure { label: string; value: number; unit: Unit }
interface Item { name: string; detail: string; value: number; tone: "go" | "wait" | "stop"; status: string; facts: Figure[]; why: string; note?: string; entity?: string }

const MARK = { go: ["check", "ok"], wait: ["clock", "forecast"], stop: ["alert", "now"] } as const
/** One row of a list is one real document, so its money is written out in full. */
const exact = (value: number, unit: Unit) => (unit === "usd" ? money(value) : fmt(value, unit))

/** Things to act on, most urgent first, and for the picked one the sums behind the call and a note to copy. */
export function Worklist({ block, order }: { block: Block; order: number }) {
  const { view, still } = useBoard()
  const [at, setAt] = useState(0)
  const [copied, setCopied] = useState("")
  const side = useRef<HTMLDivElement>(null)
  const items = (block.items as Item[]).filter((item) => !view.entity || !item.entity || item.entity === view.entity)
  const item = items[Math.min(at, items.length - 1)]
  const pick = (index: number) => {
    setAt(index)
    if (matchMedia("(max-width: 960px)").matches) side.current?.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" })
  }
  return (
    <>
      <Tile span={item ? 7 : 12} order={order}>
        <Head title={block.title} sub={block.sub} />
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
        <div className="k-span-5 k-work-side" ref={side}>
          <Tile order={order + 1}>
            <Head title={`${item.status}: ${item.name}`} sub={item.detail} />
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
