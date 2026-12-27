import { useWidth } from "../charts/useWidth"
import { fmt, money, monthName, signedMoney } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import { motion } from "motion/react"
import type { Block, Unit } from "../types"
import { Head, SPRING, Tile } from "../ui"

interface Step { id: string; label: string; detail: string; icon: string; unit: Unit; invert?: boolean }
interface Split { since: string; before: number; after: number; cause: string | null; steps: Record<string, [number, number]>; effects: Record<string, number> }

/** How wide the pipe is after each step: 1 means as good as before, 0.7 means 30% lost on the way. */
export function widths(steps: Step[], split: Split): number[] {
  let wide = 1
  return steps.map((step) => {
    const [then, now] = split.steps[step.id]
    wide *= step.invert ? then / now : now / then
    return wide
  })
}
/** A pipe with straight runs and a smooth neck in the middle of each step. */
export function pipe(sizes: number[], width: number, middle: number, full: number): string {
  const column = width / sizes.length
  const half = (size: number) => (Math.min(size, 1.5) * full) / 2
  const edge = (side: 1 | -1, back: boolean) => {
    const parts = sizes.map((size, index) => {
      const from = half(index ? sizes[index - 1] : 1)
      const to = half(size)
      const start = column * index + column * 0.34
      const stop = column * index + column * 0.66
      const bend = (stop - start) / 2
      const right = index === sizes.length - 1 ? width : column * (index + 1)
      return back
        ? `L${stop},${middle + side * to} C${stop - bend},${middle + side * to} ${start + bend},${middle + side * from} ${start},${middle + side * from}`
        : `L${start},${middle + side * from} C${start + bend},${middle + side * from} ${stop - bend},${middle + side * to} ${stop},${middle + side * to} L${right},${middle + side * to}`
    })
    return back ? parts.reverse().join(" ") : parts.join(" ")
  }
  return `M0,${middle - full / 2} ${edge(-1, false)} L${width},${middle + half(sizes[sizes.length - 1])} ${edge(1, true)} L0,${middle + full / 2} Z`
}

export function Flow({ block, order }: { block: Block; order: number }) {
  const { model, view, set, month, still } = useBoard()
  const steps: Step[] = block.steps
  const [ref, width] = useWidth<HTMLDivElement>()
  const names = view.entity ? [view.entity] : model.entities
  const rows = names.map((name) => ({ name, split: block.splits[name]?.[month] as Split | undefined })).filter((row): row is { name: string; split: Split } => !!row.split)
  if (!rows.length) return null
  const worst = [...rows].sort((a, b) => b.split.after - b.split.before - (a.split.after - a.split.before))[0]
  const { split } = worst
  const cause = steps.find((step) => step.id === split.cause)
  const rose = split.after > split.before
  const title = !cause ? "No step got worse" : rose ? `${worst.name}: ${block.advice[cause.id]}` : `${worst.name} got cheaper`
  const single = rows.length === 1
  const full = single ? 88 : 34
  const height = single ? 108 : 48
  return (
    <Tile span={block.span} order={order}>
      <Head title={title} sub={`${monthName(month)} against ${monthName(split.since)}${block.note ? `, ${block.note}` : ""}`}>
        <span className="k-key"><i className="lost" />Lost on the way</span>
      </Head>
      <div className={`k-flow ${single ? "single" : ""}`}>
        <div className="k-flow-row k-flow-heads">
          <span />
          <div style={{ gridTemplateColumns: `repeat(${steps.length}, 1fr)` }}>
            {steps.map((step) => <span key={step.id} title={step.detail}><Icon name={step.icon} />{step.label}</span>)}
          </div>
          <span>{block.result}</span>
        </div>
        {rows.map(({ name, split }, index) => {
          const sizes = widths(steps, split)
          return (
            <button type="button" key={name} className="k-flow-row" aria-pressed={single} onClick={() => set({ entity: single ? null : name })}>
              <b>{name}</b>
              <div ref={index ? undefined : ref}>
                <svg width={width} height={height} aria-hidden>
                  <path className="was" d={pipe(sizes.map(() => 1), width, height / 2, full)} />
                  <motion.path className="is" initial={false} animate={{ d: pipe(sizes, width, height / 2, full) }} transition={still ? { duration: 0 } : SPRING} />
                </svg>
                <div className="k-flow-values" style={{ gridTemplateColumns: `repeat(${steps.length}, 1fr)` }}>
                  {steps.map((step) => {
                    const [then, now] = split.steps[step.id]
                    const bad = split.cause === step.id && split.after > split.before
                    return <span key={step.id} className={bad ? "bad" : ""}><strong>{fmt(now, step.unit)}</strong>{(single || bad) && <small>was {fmt(then, step.unit)}</small>}</span>
                  })}
                </div>
              </div>
              <span className="cost"><b>{money(split.after)}</b><small>{Math.abs(split.after / split.before - 1) < 0.05 ? "Steady" : `${signedMoney(split.after - split.before)}`}</small></span>
            </button>
          )
        })}
      </div>
    </Tile>
  )
}
