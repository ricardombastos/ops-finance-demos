import { useId, useState, type KeyboardEvent, type PointerEvent } from "react"
import { bisector } from "d3-array"
import { scaleLinear } from "d3-scale"
import { line } from "d3-shape"
import { motion } from "motion/react"
import { dayName, fmt, monthName, stamp } from "../format"
import { clearest, reach, seats, type Spot } from "../measures"
import { useBoard } from "../state"
import type { Series } from "../types"
import { useWidth } from "./useWidth"

const DAY = 86_400_000
const nearest = bisector((point: [string, number]) => stamp(point[0])).center

/** One series against its limit. The limit is the zone it guards, and dots mean "not yet". */
export function Trend({ series, height = 260 }: { series: Series; height?: number }) {
  const { still } = useBoard()
  const clip = useId()
  const [ref, width] = useWidth<HTMLDivElement>()
  const [at, setAt] = useState<number | null>(null)
  const { points, limit, unit, op } = series
  const values = points.map((point) => point[1])
  const last = points[points.length - 1]
  const inset = { top: 26, right: series.expected ? 26 : 20, bottom: 26, left: 6 }
  const zoneWidth = width - inset.left * 2
  const ends = series.expected ? stamp(series.expected) : stamp(last[0])
  const x = scaleLinear([stamp(points[0][0]), ends], [inset.left, width - inset.right])
  const y = scaleLinear(reach(values, series), [height - inset.bottom, inset.top])
  const edge = y(limit)
  const zone = op === ">" ? { y: inset.top - 14, height: Math.max(edge - inset.top + 14, 0) } : { y: edge, height: Math.max(height - inset.bottom - edge, 0) }
  const path = line<[string, number]>().x((point) => x(stamp(point[0]))).y((point) => y(point[1]))(points) ?? ""
  const word = op === ">" ? "Limit" : "Floor"
  const every = Math.ceil(points.length / Math.max(Math.floor((width - 90) / 46), 2))
  const shown = at === null ? null : points[at]
  const move = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect()
    setAt(nearest(points, x.invert(event.clientX - box.left)))
  }
  const keys = (event: KeyboardEvent) => {
    const step = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0
    if (!step) return
    event.preventDefault()
    setAt((old) => Math.min(Math.max((old ?? points.length - 1) + step, 0), points.length - 1))
  }
  // The value goes where the line is not: after a fall that is to the right (or below, at the chart's edge), after a rise above.
  const falling = values.length > 1 && last[1] < values[values.length - 2]
  const beside = falling && !!series.expected
  const valueAt = beside ? { dx: 7, dy: -7 } : falling ? { dx: 4, dy: 21 } : { dx: 4, dy: -11 }
  // The limit's name sits inside its zone, at the end where neither the line nor the latest value is in the way.
  const name = `${word} ${fmt(limit, unit)}`
  const drawn: Spot[] = [...points.map((point): Spot => [x(stamp(point[0])), y(point[1])]), ...(series.expected ? [[x(ends), edge] as Spot] : [])]
  const told = y(last[1]) + valueAt.dy - 5
  const value: Spot[] = [[x(stamp(last[0])) + valueAt.dx - (beside ? 0 : 56), told], [x(stamp(last[0])) + valueAt.dx + (beside ? 56 : 0), told]]
  const places = seats(name, { left: inset.left + 6, right: inset.left + zoneWidth - 6, y: edge, under: op === "<" })
  const seat = places[clearest([drawn, value], places)]
  return (
    <div className="k-trend" ref={ref}>
      <svg
        width={width} height={height} role="img" tabIndex={0} onPointerMove={move} onPointerLeave={() => setAt(null)} onKeyDown={keys}
        onBlur={() => setAt(null)}
        aria-label={`${series.entity}, ${series.label}: ${fmt(last[1], unit)}, ${word.toLowerCase()} ${fmt(limit, unit)}`}
      >
        <clipPath id={clip}><rect x={0} y={zone.y} width={width} height={zone.height} /></clipPath>
        <rect className={`k-zone ${zone.height > height / 2 ? "most" : ""}`} x={inset.left} y={zone.y} width={zoneWidth} height={zone.height} rx={3} />
        <line className="k-edge" x1={inset.left} x2={inset.left + zoneWidth} y1={edge} y2={edge} />
        <text className="k-edge-name" x={seat.x} textAnchor={seat.anchor} y={seat.baseline}>{name}</text>
        <motion.path key={series.id} className="k-line" d={path} initial={still ? false : { pathLength: 0 }} animate={{ pathLength: 1 }}
          transition={{ duration: 0.45, ease: "easeOut" }} />
        <path className="k-line past" d={path} clipPath={`url(#${CSS.escape(clip)})`} />
        {series.expected && (
          <>
            <line className="k-ahead" x1={x(stamp(last[0])) + 6} y1={y(last[1])} x2={x(ends) - 5} y2={edge} />
            <circle className="k-hit" cx={x(ends)} cy={edge} r={4} />
            <text className="k-tick ahead" x={x(ends)} y={height - 7} textAnchor="middle">{dayName(series.expected)}</text>
          </>
        )}
        {points.map((point, index) => {
          const fromEnd = points.length - 1 - index
          if (fromEnd % every || (series.expected && x(ends) - x(stamp(point[0])) < 44)) return null
          return <text key={point[0]} className="k-tick" x={x(stamp(point[0]))} y={height - 7} textAnchor={index ? "middle" : "start"}>{monthName(point[0])}</text>
        })}
        {shown ? (
          <>
            <line className="k-cross" x1={x(stamp(shown[0]))} x2={x(stamp(shown[0]))} y1={inset.top - 14} y2={height - inset.bottom} />
            <circle className="k-dot" cx={x(stamp(shown[0]))} cy={y(shown[1])} r={4.5} />
          </>
        ) : (
          <circle className={`k-dot ${series.status}`} cx={x(stamp(last[0]))} cy={y(last[1])} r={4} />
        )}
        {!shown && <text className="k-value" x={x(stamp(last[0])) + valueAt.dx} y={y(last[1]) + valueAt.dy} textAnchor={beside ? "start" : "end"}>{fmt(last[1], unit)}</text>}
      </svg>
      {shown && (
        <div className="k-tip" style={{ left: Math.min(Math.max(x(stamp(shown[0])), 56), width - 56), top: Math.max(y(shown[1]) - 58, 0) }}>
          <b>{fmt(shown[1], unit)}</b><span>{monthName(shown[0])} {shown[0].slice(0, 4)}</span>
        </div>
      )}
    </div>
  )
}
export const daysBetween = (from: string, to: string) => Math.round((stamp(to) - stamp(from)) / DAY)
