import { useState, type CSSProperties } from "react"
import { scaleLinear } from "d3-scale"
import { motion } from "motion/react"
import { useWidth } from "../charts/useWidth"
import { fmt, inline, monthName, tick } from "../format"
import { beside, fill, headed, measure, pick, ranked, roomFor } from "../measures"
import { useBoard } from "../state"
import type { Block } from "../types"
import { GLIDE, Head, Tile } from "../ui"

const INSET = { left: 40, right: 4, top: 26, bottom: 46 }
const AIR = 6 // no circle touches an edge or the line under the chart

/** Two measures against each other, with a third as the size of the circle. Every month is drawn on the same scales, so a circle that moves has really moved. */
export function Bubble({ block, order }: { block: Block; order: number }) {
  const { model, view, set, month, still, dark } = useBoard()
  const [ref, width, height] = useWidth<HTMLDivElement>()
  const [over, setOver] = useState<string | null>(null)
  const [across, up, size] = [block.x, block.y, block.size].map((id: string) => model.measures.find((item) => item.id === id)!)
  const shades = model.shades[dark ? "dark" : "light"]
  const read = (entity: string, day: string, reading: string) => {
    const rows = pick(model, day, entity)
    return [across, up, size].map((item) => measure(rows, item, reading))
  }
  const every = model.runs.flatMap((run) => model.entities.flatMap((entity) => model.readings.map((reading) => read(entity, run.month, reading.id))))
  const most = Math.max(...every.map((values) => values[2])) || 1
  const largest = Math.min(Math.max(width * 0.085, 24), 54)
  const radius = (value: number) => Math.max(Math.sqrt(Math.max(value, 0) / most) * largest, 5)
  const floor = height - INSET.bottom
  const x = scaleLinear(roomFor(every.map((values) => [values[0], radius(values[2]) + AIR]), width - INSET.left - INSET.right), [INSET.left, width - INSET.right])
  const y = scaleLinear(roomFor(every.map((values) => [values[1], radius(values[2]) + AIR]), floor - INSET.top), [floor, INSET.top])
  const real = (at: number, part: number) => at >= 0 || every.some((values) => values[part] < 0) // no mark below zero for what cannot be below zero
  const rows = model.entities
    .map((entity) => {
      const values = read(entity, month, view.reading)
      return { entity, values, x: x(values[0]), y: y(values[1]), r: radius(values[2]), wide: Math.min(entity.length * 7.2, 170) }
    })
    .sort((one, two) => Number(two.entity === model.focus) - Number(one.entity === model.focus) || two.r - one.r)
  const names = beside(rows, { left: INSET.left, right: width, top: INSET.top - 8, bottom: floor - 2 })
  const ranks = ranked(model, up, month, view.reading)
  const shown = rows.find((row) => row.entity === over)
  const move = still ? { duration: 0 } : GLIDE
  const off = (entity: string) => (view.entity && view.entity !== entity ? "off" : "")
  const words = ([a, b, c]: number[]) => [`${fmt(a, across.unit)} ${inline(across.label)}`, `${fmt(b, up.unit)} ${inline(up.label)}`, `${fmt(c, size.unit)} ${inline(size.label)}`]
  return (
    <Tile span={block.span} order={order}>
      <Head title={fill(headed(block.title, month, view.reading), { leader: ranks[0].entity, last: ranks[ranks.length - 1].entity })} sub={`Size is ${inline(size.label)}, ${monthName(month)}`} />
      <div className="k-bubbles" ref={ref} onPointerLeave={() => setOver(null)}>
        <svg width={width} height={height} aria-hidden>
          <text x={0} y={11}>{up.label}</text>
          {y.ticks(4).filter((at) => real(at, 1) && y(at) > INSET.top + 4 && y(at) < floor - 4).map((at) => <text key={at} x={0} y={y(at) + 4}>{tick(at, up.unit)}</text>)}
          <line className="k-base" x1={INSET.left} x2={width} y1={floor} y2={floor} />
          {x.ticks(Math.max(Math.floor(width / 120), 2)).filter((at) => real(at, 0) && x(at) < width - 12).map((at) => <text key={at} x={x(at)} y={floor + 19} textAnchor="middle">{tick(at, across.unit)}</text>)}
          <text x={width} y={height - 4} textAnchor="end">{across.label}</text>
          {shown && <path className="k-cross" d={`M${INSET.left},${shown.y}H${shown.x - shown.r}M${shown.x},${shown.y + shown.r}V${floor}`} />}
        </svg>
        {rows.map((row) => (
          <motion.button key={row.entity} type="button" className={off(row.entity)} aria-pressed={view.entity === row.entity} aria-label={`${row.entity}: ${words(row.values).join(", ")}`}
            initial={false} animate={{ left: row.x - row.r, top: row.y - row.r, width: row.r * 2, height: row.r * 2 }} transition={move} style={{ "--fill": shades[row.entity][0] } as CSSProperties}
            onPointerEnter={() => setOver(row.entity)} onFocus={() => setOver(row.entity)} onBlur={() => setOver(null)}
            onClick={() => set({ entity: view.entity === row.entity ? null : row.entity })} />
        ))}
        {rows.map((row, index) => {
          const seat = names[index]
          return seat && (
            <motion.span key={row.entity} aria-hidden className={`name ${seat.side} ${off(row.entity)}`} initial={false} animate={{ left: seat.left, top: seat.top }} transition={move} style={{ width: row.wide }}>{row.entity}</motion.span>
          )
        })}
        {shown && (
          <div className="k-tip" style={{ left: Math.min(Math.max(shown.x, 96), width - 96), top: shown.y - shown.r > 98 ? shown.y - shown.r - 98 : shown.y + shown.r + 10 }}>
            <b>{shown.entity}</b>{words(shown.values).map((line) => <span key={line}>{line}</span>)}
          </div>
        )}
      </div>
    </Tile>
  )
}
