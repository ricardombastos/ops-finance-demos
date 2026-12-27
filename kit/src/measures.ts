import type { Axis, Fact, Measure, Model, Unit } from "./types"

/** Counts are added first and divided last, so a filter can never average an average. */
export function measure(rows: Fact[], item: Measure, reading: string): number {
  const add = (field: string) => rows.reduce((sum, row) => sum + Number(row[field] ?? 0), 0)
  const top = add(item.num[reading])
  if (!item.den) return top
  const bottom = add(item.den[reading])
  return bottom ? top / bottom : 0
}
export const pick = (model: Model, month: string, entity: string | null) =>
  model.facts.filter((row) => row.month === month && (!entity || row.entity === entity))

export function ranked(model: Model, item: Measure, month: string, reading: string) {
  const sign = item.good === "down" ? 1 : -1
  return model.entities
    .map((entity) => ({ entity, value: measure(pick(model, month, entity), item, reading) }))
    .sort((a, b) => sign * (a.value - b.value))
}
/** The end of a bar scale, and the part of it a limit guards: under a floor, or past a ceiling. */
export function guarded(values: number[], rule?: { op: ">" | "<"; limit: number }) {
  const most = Math.max(...values)
  if (!rule) return { top: most, from: 0, to: 0 }
  const top = rule.limit >= most ? rule.limit * 1.12 : most
  return rule.op === "<" ? { top, from: 0, to: rule.limit } : { top, from: rule.limit, to: top }
}
/** The scale for dots. Bars have to start at zero, so shares of 91% and 96% look alike; dots only have to be in order. */
export function spread(values: number[], rule?: { op: ">" | "<"; limit: number }) {
  const all = rule ? [...values, rule.limit] : values
  const low = Math.min(...all)
  const high = Math.max(...all)
  const pad = (high - low || Math.abs(high) * 0.1 || 1) * 0.12
  const from = low >= 0 ? Math.max(low - pad, 0) : low - pad
  const to = high + pad
  const zone: [number, number] = !rule ? [from, from] : rule.op === "<" ? [from, rule.limit] : [rule.limit, to]
  return { from, to, zone }
}
/** How a limit's slider moves: in points, cents or whole steps, and never past all of something. */
export function limitScale({ unit, start }: { unit: Unit; start: number }) {
  const [scale, step] = ({ pct: [100, 0.5], ratio: [100, 5], price: [100, 5], rate: [1, 0.5] } as Record<string, [number, number]>)[unit] ?? [1, Math.max(start / 50, 0.1)]
  const most = unit === "pct" && start <= 1 ? Math.min(start * 2, 1) : start * 2
  return { scale, step, max: most * scale }
}
/** The choices after one is changed. Two that cannot be the same, such as from and to, trade places. */
export function picked(axes: Axis[], at: number[], axis: number, next: number): number[] {
  const after = at.map((value, index) => (index === axis ? next : value))
  const other = axes.findIndex((item) => item.id === axes[axis].swaps_with)
  if (other >= 0 && after[other] === next) after[other] = at[axis]
  return after
}
export const fill = (text: string, values: Record<string, string>) => text.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "")

/** Position of one choice per axis in a table stored row by row. */
export const cellIndex = (sizes: number[], at: number[]) => sizes.reduce((index, size, axis) => index * size + at[axis], 0)
