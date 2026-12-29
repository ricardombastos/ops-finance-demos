import { fmt, money } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Unit } from "../types"
import { Button, Head, Tile } from "../ui"

interface Step { label: string; value: number; total?: boolean; tone?: "go" | "wait" | "stop" }

/** One amount walked to another. Solid bars are totals, and the bars between them are what was taken off or added. */
export function Bridge({ block, order }: { block: Block; order: number }) {
  const { set } = useBoard()
  const steps = block.steps as Step[]
  const exact = (value: number) => (block.unit === "usd" ? money(value) : fmt(value, block.unit as Unit))
  let running = 0
  const bars = steps.map((step) => {
    const from = step.total ? 0 : running
    running = step.total ? step.value : running + step.value
    return { ...step, low: Math.min(from, running), high: Math.max(from, running) }
  })
  const most = Math.max(...bars.map((bar) => bar.high), 1)
  return (
    <Tile span={block.span} order={order}>
      <Head title={block.title} sub={block.sub}>
        {block.go && <Button icon="next" kind="primary" onClick={() => set({ page: block.go.page })}>{block.go.label}</Button>}
      </Head>
      <ol className="k-bridge">
        {bars.map((bar) => (
          <li key={bar.label} className={`${bar.total ? "total" : ""} ${bar.value ? bar.tone ?? "" : ""}`}>
            <span className="track" aria-hidden="true"><i style={{ "--from": `${(bar.low / most) * 100}%`, "--size": `${((bar.high - bar.low) / most) * 100}%` } as React.CSSProperties} /></span>
            <span className="label">{!bar.total && bar.value !== 0 && bar.tone === "stop" && <Icon name="alert" />}{bar.label}</span>
            <b>{!bar.total && bar.value > 0 ? "+" : ""}{exact(bar.value)}</b>
          </li>
        ))}
      </ol>
      {block.note && <p className="k-prose k-bridge-note">{block.note}</p>}
    </Tile>
  )
}
