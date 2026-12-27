import { line } from "d3-shape"

/** A small trend. Its range is never tighter than 30% of its level, so a flat series looks flat. */
export function Spark({ values, width = 76, height = 22, tone = "" }: { values: number[]; width?: number; height?: number; tone?: string }) {
  if (values.length < 2) return <span style={{ width, height, display: "inline-block" }} />
  const top = Math.max(...values)
  const low = Math.min(...values)
  const room = Math.max(top - low, Math.abs(top) * 0.3) || 1
  const middle = (top + low) / 2
  const x = (index: number) => 2 + (index * (width - 7)) / (values.length - 1)
  const y = (value: number) => height / 2 - ((value - middle) / room) * (height - 6)
  const path = line<number>().x((_, index) => x(index)).y(y)(values) ?? ""
  return (
    <svg className={`k-spark ${tone}`} width={width} height={height} aria-hidden>
      <path d={path} />
      <circle cx={x(values.length - 1)} cy={y(values[values.length - 1])} r={2.25} />
    </svg>
  )
}
