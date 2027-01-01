import type { Unit } from "./types"

/** Python rounds an exact half to the even digit; toFixed rounds it up. They agree everywhere else. */
const round = (value: number, digits: number) => {
  const scaled = Math.abs(value) * 10 ** digits
  const half = Number.isInteger(value * 2 ** (digits + 1)) && scaled % 1 === 0.5
  if (!half) return value.toFixed(digits)
  const low = Math.floor(scaled)
  return ((Math.sign(value) * (low % 2 ? low + 1 : low)) / 10 ** digits).toFixed(digits)
}
export const commas = (value: number) => Number(round(value, 0)).toLocaleString("en-US")

/** The same rules as engine/rules.py fmt(). parity.json holds worked examples both sides are tested on. */
export function fmt(value: number, unit: Unit): string {
  switch (unit) {
    case "pct":
      return `${round(value * 100, 1)}%`
    case "usd": {
      const sign = value < 0 ? "-" : ""
      const size = Math.abs(value)
      if (size >= 1e9) return `${sign}$${round(size / 1e9, 1)}B`
      if (size >= 1e6) return `${sign}$${round(size / 1e6, 1)}M`
      if (size >= 1e3) return `${sign}$${round(size / 1e3, 1)}K`
      return `${sign}$${commas(size)}`
    }
    case "price":
      return `${value < 0 ? "-" : ""}$${Number(round(Math.abs(value), 2)).toLocaleString("en-US", { minimumFractionDigits: 2 })}`
    case "ratio":
      return `${round(value, 2)}x`
    case "days":
    case "weeks":
      return `${round(value, 1).replace(/\.0$/, "")} ${unit}`
    case "count":
      return commas(value)
    default:
      return round(value, 1)
  }
}
export const money = (value: number) => `${value < 0 ? "-" : ""}$${commas(Math.abs(value))}`
export const signedMoney = (value: number) => (Math.round(value) > 0 ? `+${money(value)}` : money(value))
export const signedPct = (value: number, digits = 0) => `${value > 0 ? "+" : ""}${(value * 100).toFixed(digits)}%`

/** A rate moves in points, everything else in percent. "38% to 46%" is +8 points, not +21%. */
export function changeText(before: number, after: number, unit: Unit): string {
  if (unit === "pct") {
    const points = (after - before) * 100
    return `${points >= 0.05 ? "+" : ""}${(Math.abs(points) < 0.05 ? 0 : points).toFixed(1)} pts`
  }
  return before ? signedPct(after / before - 1, 1) : ""
}

/** How far a value is from its limit, in the value's own unit. */
export function toLimit(value: number, limit: number, unit: Unit, past: boolean): [string, string] {
  const gap = Math.abs(value - limit)
  return [past ? "Past by" : "Room left", unit === "pct" ? `${round(gap * 100, 1)} pts` : fmt(gap, unit)]
}

/** A figure of a what-if: whole dollars instead of $1.2K, and a plus sign when it is a change. */
export function amount(value: number, unit: Unit, signed = false): string {
  const text = unit === "usd" ? money(value) : fmt(value, unit)
  return signed && value > 0 && /[1-9]/.test(text) ? `+${text}` : text
}
/** How a key figure moved since the month before. */
export function change(before: number, after: number, unit: Unit): { text: string; up: boolean; steady: boolean } {
  const up = after >= before
  const steady = unit === "pct" ? Math.abs(after - before) < 0.001 : before !== 0 && Math.abs(after / before - 1) < 0.01
  if (steady || after === before) return { text: "Steady", up, steady: true }
  return { text: changeText(before, after, unit) || `${up ? "up" : "down"} from ${fmt(before, unit)}`, up, steady: false }
}

const NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
const parts = (day: string) => day.split("-").map(Number)
export const monthName = (day: string) => NAMES[parts(day)[1] - 1]
export const monthLong = (day: string) => FULL[parts(day)[1] - 1]
export const monthYear = (day: string) => `${monthLong(day)} ${parts(day)[0]}`
/** A no-break space keeps "Jan 24" on one line. */
export const dayName = (day: string) => `${monthName(day)}\u00a0${parts(day)[2]}`
export const stamp = (day: string) => Date.UTC(parts(day)[0], parts(day)[1] - 1, parts(day)[2])
export const shortLabel = (label: string) => label.replace(/ \(.*\)$/, "")

/** A share of a whole, in whole percent. A small part is never called nothing, and a large one never all. */
export const portion = (share: number) => (share > 0 && share < 0.005 ? "<1%" : share < 1 && share >= 0.995 ? ">99%" : `${Math.round(share * 100)}%`)
/** A value on an axis: 40% and not 40.0%, $20 and not $20.00. */
export const tick = (value: number, unit: Unit) => fmt(value, unit).replace(/\.0+(?!\d)/, "")
/** A short name stays on one line inside a headline. */
export const whole = (name: string) => (name.length <= 14 ? name.replaceAll(" ", "\u00a0") : name)
/** A label inside a sentence. An abbreviation keeps its capitals. */
export const inline = (label: string) => (/^[A-Z][A-Z0-9]/.test(label) ? label : label[0].toLowerCase() + label.slice(1))
