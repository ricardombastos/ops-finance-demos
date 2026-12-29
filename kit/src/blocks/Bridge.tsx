import { fmt, money } from "../format"
import type { Block, Unit } from "../types"
import { Head, Tile } from "../ui"

interface Step { label: string; value: number; total?: boolean; tone?: "go" | "wait" | "stop" }

/** One total walked to another, as the lines of a statement: what was taken off or added, and what is left. */
export function Bridge({ block, order }: { block: Block; order: number }) {
  const steps = block.steps as Step[]
  const exact = (value: number) => (block.unit === "usd" ? money(value) : fmt(value, block.unit as Unit))
  return (
    <Tile span={block.span} order={order}>
      <Head title={block.title} sub={block.sub} />
      <dl className="k-sum k-bridge">
        {steps.map((step) => (
          <div key={step.label} className={step.total ? "total" : step.value ? step.tone ?? "" : ""}><dt>{step.label}</dt><dd>{!step.total && step.value > 0 ? "+" : ""}{exact(step.value)}</dd></div>
        ))}
      </dl>
      {block.note && <p className="k-prose">{block.note}</p>}
    </Tile>
  )
}
