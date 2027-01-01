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
/** Which row a title is about: the best one, unless the title only names the last. */
export const subject = (title: string, rows: number) => (title.includes("{last}") && !title.includes("{leader}") ? rows - 1 : 0)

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
/** The scale of a trend: room above and below the line and its limit, and nothing under zero unless a value is. */
export function reach(values: number[], rule: { op: ">" | "<"; limit: number }): [number, number] {
  const low = Math.min(...values, rule.limit)
  const high = Math.max(...values, rule.limit)
  const gap = (high - low || Math.abs(high) || 1) * 0.22
  const from = low - (rule.op === "<" ? gap : gap / 2)
  return [low < 0 ? from : Math.max(from, 0), high + gap]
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

/** Where each option sits along a chart: one step apart, or by its own value, so uneven steps look uneven. */
export const places = (options: { value: unknown }[], scale?: string) => options.map((option, index) => (scale === "value" ? Number(option.value) : index))

/** Which labels fit when each needs `room` pixels, picked from the right so that the last one always shows. */
export const roomy = (spots: number[], room: number) =>
  spots.reduceRight<number[]>((kept, spot, index) => (!kept.length || spots[kept[0]] - spot >= room ? [index, ...kept] : kept), [])

export type Spot = [x: number, y: number]
export interface Box { left: number; right: number; top: number; bottom: number }

/** How far a drawn line stays above or below a box, in pixels: 0 when it runs through it. */
export function clearance(spots: Spot[], box: Box): number {
  let least = Infinity
  spots.forEach((end, index) => {
    const start = spots[index - 1] ?? end
    if (spots.length > 1 && !index) return
    const from = Math.max(Math.min(start[0], end[0]), box.left)
    const to = Math.min(Math.max(start[0], end[0]), box.right)
    if (from > to) return
    const at = (x: number) => (end[0] === start[0] ? end[1] : start[1] + ((end[1] - start[1]) * (x - start[0])) / (end[0] - start[0]))
    const [high, low] = [Math.min(at(from), at(to)), Math.max(at(from), at(to))]
    least = Math.min(least, Math.max(box.top - low, high - box.bottom, 0))
  })
  return least
}
/** Which seat a name takes: the first one that every line leaves free, or else the one with the most room. */
export function clearest(lines: Spot[][], seats: Box[], room = 5): number {
  const free = seats.map((seat) => Math.min(...lines.map((spots) => clearance(spots, seat))))
  const first = free.findIndex((space) => space >= room)
  return first >= 0 ? first : free.indexOf(Math.max(...free))
}
/** The seats for the name of a level line: at its left or right end, on the side asked for first and then on the other. */
export function seats(name: string, { left, right, y, under, first = "left" }: { left: number; right: number; y: number; under: boolean; first?: "left" | "right" }) {
  const wide = name.length * 6.6
  return [under, !under].flatMap((below) => (first === "left" ? [true, false] : [false, true]).map((start) => {
    const from = start ? left : right - wide
    const baseline = below ? y + 15 : y - 7
    return { left: from, right: from + wide, top: baseline - 11, bottom: baseline + 3, x: start ? left : right, baseline, anchor: start ? "start" as const : "end" as const }
  }))
}

/** The title for a month: its own if it has one, then the reading's, then the one that always holds. */
export const headed = (title: Record<string, string>, month: string, reading: string) => title[month] ?? title[reading] ?? title.same

/** The stretch of a scale that holds every circle whole: all values, and room in pixels for each radius. */
export function roomFor(points: [value: number, radius: number][], pixels: number): [number, number] {
  const values = points.map(([value]) => value)
  const low = Math.min(...values)
  const high = Math.max(...values)
  const pad = high > low ? 0 : Math.abs(high) * 0.1 || 1
  const all: [number, number][] = [...points, [low - pad, 0], [high + pad, 0]]
  let [from, to] = [low - pad, high + pad]
  for (let round = 0; round < 14; round++) { // the room takes up room itself, so it settles in a few rounds
    const unit = (to - from) / pixels
    from = Math.min(...all.map(([value, radius]) => value - radius * unit))
    to = Math.max(...all.map(([value, radius]) => value + radius * unit))
  }
  return [from, to]
}
export interface Circle { x: number; y: number; r: number; wide: number }
/** Where each circle's name goes: the first side where it covers no circle, no other name and no edge. Null when all four are
 * taken, and then the name shows when the circle is pointed at. Hand in the circle that matters most first. */
export function beside(circles: Circle[], frame: Box, taken: Box[] = [], high = 18): (Box & { side: "right" | "left" | "above" | "below" } | null)[] {
  const put = [...taken]
  const meets = (a: Box, b: Box) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom
  const covers = (box: Box, { x, y, r }: Circle) => Math.hypot(Math.max(box.left - x, 0, x - box.right), Math.max(box.top - y, 0, y - box.bottom)) < r + 1
  return circles.map(({ x, y, r, wide }) => {
    const seats = ([["right", x + r + 8, y - high / 2], ["left", x - r - 8 - wide, y - high / 2], ["above", x - wide / 2, y - r - 4 - high], ["below", x - wide / 2, y + r + 4]] as const)
      .map(([side, left, top]) => ({ side, left, right: left + wide, top, bottom: top + high }))
    const seat = seats.find((box) => box.left >= frame.left && box.right <= frame.right && box.top >= frame.top && box.bottom <= frame.bottom
      && !put.some((other) => meets(box, other)) && !circles.some((circle) => covers(box, circle)))
    if (seat) put.push(seat)
    return seat ?? null
  })
}
/** Each part's share of the whole, and its angles in radians from twelve o'clock. A part below zero counts as nothing. */
export function slices(values: number[]): { from: number; to: number; share: number }[] {
  const sizes = values.map((value) => Math.max(value, 0))
  const whole = sizes.reduce((sum, size) => sum + size, 0)
  let at = 0
  return sizes.map((size) => {
    const share = whole ? size / whole : 0
    const from = at
    at += share * Math.PI * 2
    return { from, to: at, share }
  })
}

/** Position of one choice per axis in a table stored row by row. */
export const cellIndex = (sizes: number[], at: number[]) => sizes.reduce((index, size, axis) => index * size + at[axis], 0)
