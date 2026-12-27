import type { Fact, Measure, Model } from "./types"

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
export const fill = (text: string, values: Record<string, string>) => text.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "")

/** Position of one choice per axis in a table stored row by row. */
export const cellIndex = (sizes: number[], at: number[]) => sizes.reduce((index, size, axis) => index * size + at[axis], 0)
