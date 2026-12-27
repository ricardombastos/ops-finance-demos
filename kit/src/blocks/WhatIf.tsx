import { useState, type PointerEvent } from "react"
import { scaleLinear } from "d3-scale"
import { area, line } from "d3-shape"
import { useWidth } from "../charts/useWidth"
import { amount } from "../format"
import { cellIndex, fill, picked } from "../measures"
import { useBoard } from "../state"
import type { Axis, Block, Unit } from "../types"
import { Button, Call, Choice, Head, Slide, Tile } from "../ui"

/** value, low, high, which call it is, then one number for each figure after the first. */
type Cell = [value: number, low: number, high: number, call: number, ...rest: number[]] | null
interface Figure { label: string; unit: Unit; signed?: boolean }

/** Inputs that look up an answer Python worked out ahead of time, so it is instant and there is one formula. */
export function WhatIf({ block, order }: { block: Block; order: number }) {
  const { model } = useBoard()
  const axes: Axis[] = block.axes
  const cells: Cell[] = block.cells
  const [main, ...rest]: Figure[] = block.figures
  const show = (value: number, figure = main) => amount(value, figure.unit, figure.signed)
  const [at, setAt] = useState(() => axes.map((axis) => axis.default))
  const [copied, setCopied] = useState(false)
  const [ref, width] = useWidth<HTMLDivElement>()
  const sizes = axes.map((axis) => axis.options.length)
  const cell = cells[cellIndex(sizes, at)]
  const along = axes.findIndex((axis) => axis.id === block.chart.x)
  const curve = axes[along].options.map((_, index) => ({ index, cell: cells[cellIndex(sizes, at.map((value, axis) => (axis === along ? index : value)))] })).filter((point): point is { index: number; cell: NonNullable<Cell> } => !!point.cell)
  const change = (axis: number, next: number) => {
    setCopied(false)
    setAt((old) => picked(axes, old, axis, next))
  }
  const words = Object.fromEntries(axes.map((axis, index) => [axis.id, axis.options[at[index]].label]))
  const call = cell && block.calls[cell[3]]
  const note = cell && call.note && fill(call.note, { ...words, value: show(cell[0]), low: show(cell[1]), high: show(cell[2]) })
  const height = 270
  const inset = { top: 16, right: 14, bottom: 28, left: 58 }
  const ends = curve.flatMap((point) => [point.cell[1], point.cell[2]])
  const x = scaleLinear([0, axes[along].options.length - 1], [inset.left, width - inset.right])
  const y = scaleLinear([Math.min(...ends, 0), Math.max(...ends, 0)], [height - inset.bottom, inset.top]).nice(4)
  const band = area<(typeof curve)[0]>().x((point) => x(point.index)).y0((point) => y(point.cell[1])).y1((point) => y(point.cell[2]))(curve) ?? ""
  const middle = line<(typeof curve)[0]>().x((point) => x(point.index)).y((point) => y(point.cell[0]))(curve) ?? ""
  const every = Math.ceil(axes[along].options.length / Math.max(Math.floor(width / 90), 2)) // as many labels as fit
  const drag = (event: PointerEvent<SVGSVGElement>) => {
    if (event.type === "pointermove" && !event.buttons) return
    const box = event.currentTarget.getBoundingClientRect()
    const near = Math.round(x.invert(event.clientX - box.left))
    change(along, Math.min(Math.max(near, curve[0].index), curve[curve.length - 1].index))
  }
  return (
    <>
      <Tile order={order} className="k-answer">
        {cell && call ? (
          <>
            <Call tone={call.tone} name={call.name} text={call.text} />
            <dl className="k-facts wide">
              <div><dt>{main.label}</dt><dd>{show(cell[0])}</dd></div>
              <div><dt>{block.range_label ?? "Range"}</dt><dd>{show(cell[1])} to {show(cell[2])}</dd></div>
              {rest.map((figure, index) => <div key={figure.label}><dt>{figure.label}</dt><dd>{show(cell[4 + index], figure)}</dd></div>)}
            </dl>
          </>
        ) : <Call tone="wait" name="Not possible" text={fill(block.empty ?? "There is no answer for this combination.", words)} />}
        <div className="k-controls">
          <div>
            {axes.map((axis, index) => axis.control === "choice" && (
              <div key={axis.id}><h3>{axis.label}</h3>
                <Choice label={axis.label} value={String(at[index])} onChange={(id) => change(index, Number(id))} options={axis.options.map((option, position) => ({ id: String(position), label: option.label }))} />
              </div>
            ))}
          </div>
          <div>
            {axes.map((axis, index) => axis.control === "slider" && (
              <Slide key={axis.id} label={axis.label} shown={axis.options[at[index]].label} value={at[index]} min={0} max={axis.options.length - 1} step={1} onChange={(next) => change(index, next)} />
            ))}
          </div>
        </div>
        {cell && call && (
          <>
            <h3>{block.chart.title}</h3>
            <div ref={ref}>
              <svg className="k-curve" width={width} height={height} onPointerDown={drag} onPointerMove={drag} role="img" aria-label={`${block.chart.title}: ${show(cell[0])} at ${words[axes[along].id]}`}>
                {y.ticks(4).map((tick) => <text key={tick} className="k-tick" x={inset.left - 10} y={y(tick) + 4} textAnchor="end">{show(tick)}</text>)}
                <path className="k-band" d={band} />
                <line className="k-zero" x1={inset.left} x2={width - inset.right} y1={y(0)} y2={y(0)} />
                <path className="k-line" d={middle} />
                {curve.filter((point) => point.index % every === 0).map((point) => <text key={point.index} className="k-tick" x={x(point.index)} y={height - 7} textAnchor="middle">{axes[along].options[point.index].short ?? axes[along].options[point.index].label}</text>)}
                <line className="k-reach" x1={x(at[along])} x2={x(at[along])} y1={y(cell[1])} y2={y(cell[2])} />
                <circle className="k-dot" cx={x(at[along])} cy={y(cell[0])} r={5} />
              </svg>
            </div>
          </>
        )}
      </Tile>
      {note && (
        <Tile span={7} order={order + 1}>
          <Head title="Note for the team"><Button icon={copied ? "check" : "copy"} onClick={() => { navigator.clipboard?.writeText([block.why, note].filter(Boolean).join("\n\n")); setCopied(true) }}>{copied ? "Copied" : "Copy"}</Button></Head>
          {block.why && <p className="k-prose">{block.why}</p>}
          <p className="k-prose">{note}</p>
          <p className="k-foot">{[block.month, model.app.fictional].filter(Boolean).join(". ")}.</p>
        </Tile>
      )}
      <Tile span={note ? 5 : 12} order={order + 2}>
        <Head title="How it is worked out" />
        <ul className="k-bullets">{block.method.map((line: string) => <li key={line}>{line}</li>)}</ul>
      </Tile>
    </>
  )
}
