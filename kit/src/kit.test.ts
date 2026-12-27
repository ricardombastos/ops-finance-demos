import { describe, expect, it } from "vitest"
import { amount, change, changeText, dayName, fmt, signedMoney } from "./format"
import { readTest } from "./math/abtest"
import { cellIndex, fill, guarded, limitScale, measure, picked, spread } from "./measures"
import parity from "./parity.json"
import type { Unit } from "./types"

describe("numbers read the same in Python and in the browser", () => {
  it.each(parity.fmt as [number, Unit, string][])("%s as %s is %s", (value, unit, text) => {
    expect(fmt(value, unit)).toBe(text)
  })
  it.each(parity.abtest)("A/B check $test.name at $lift", ({ test, lift, reading }) => {
    const mine = readTest(test, lift)
    expect(mine.verdict).toBe(reading.verdict)
    expect(mine.needed).toBe(reading.needed)
    for (const key of ["split_chance", "lift", "low", "high", "chance"] as const) expect(mine[key]).toBeCloseTo(reading[key], 8)
  })
})
describe("a limit shades the side it warns about", () => {
  it("shades below a floor", () => expect(guarded([0.3, 0.4], { op: "<", limit: 0.2 })).toEqual({ top: 0.4, from: 0, to: 0.2 }))
  it("shades past a ceiling and leaves room to see it", () => {
    const zone = guarded([0.9, 1.0], { op: ">", limit: 1.1 })
    expect(zone.from).toBe(1.1)
    expect(zone.to).toBe(zone.top)
    expect(zone.top).toBeGreaterThan(1.1)
  })
  it("keeps a floor above every bar in view", () => expect(guarded([0.1], { op: "<", limit: 0.2 }).top).toBeGreaterThan(0.2))
})
describe("dots for values that sit close together", () => {
  const values = [0.915, 0.936, 0.946, 0.956]
  it("spreads them over the row and keeps the limit in view", () => {
    const { from, to, zone } = spread(values, { op: "<", limit: 0.9 })
    expect(from).toBeLessThan(0.9)
    expect(to).toBeGreaterThan(0.956)
    expect((0.956 - 0.915) / (to - from)).toBeGreaterThan(0.5)
    expect(zone).toEqual([from, 0.9])
  })
  it("shades past a ceiling", () => {
    const { to, zone } = spread([2.8, 3.7], { op: ">", limit: 3.3 })
    expect(zone).toEqual([3.3, to])
  })
  it("still has a scale when every value is the same", () => {
    const { from, to } = spread([0.5, 0.5])
    expect(to).toBeGreaterThan(from)
  })
})
describe("a limit can only be moved to a value that makes sense", () => {
  it("never offers more than all of something", () => expect(limitScale({ unit: "pct", start: 0.9 }).max).toBe(100))
  it("keeps a small share easy to set", () => expect(limitScale({ unit: "pct", start: 0.02 }).max).toBe(4))
  it("lets a share of budget go past 100%", () => expect(limitScale({ unit: "pct", start: 1.1 }).max).toBeCloseTo(220))
  it("moves a price by cents", () => {
    const { scale, step, max } = limitScale({ unit: "price", start: 3.3 })
    expect([scale, step, max]).toEqual([100, 5, 660])
  })
})
describe("a what-if about anything", () => {
  const options = (count: number) => Array.from({ length: count }, (_, value) => ({ value, label: String(value) }))
  const axes = [
    { id: "from", label: "", control: "choice" as const, options: options(3), default: 0, swaps_with: "to" },
    { id: "to", label: "", control: "choice" as const, options: options(3), default: 1, swaps_with: "from" },
    { id: "crew", label: "", control: "choice" as const, options: options(3), default: 0 },
  ]
  it("swaps two that cannot be the same", () => expect(picked(axes, [0, 1, 0], 0, 1)).toEqual([1, 0, 0]))
  it("leaves other choices alone", () => expect(picked(axes, [0, 1, 0], 2, 1)).toEqual([0, 1, 1]))
  it("writes a figure in its own unit, with a sign when asked", () => {
    expect([amount(492, "usd", true), amount(25.4, "count", true), amount(-0.021, "pct", true), amount(1.5, "days")]).toEqual(["+$492", "+25", "-2.1%", "1.5 days"])
  })
})
describe("filters still add up", () => {
  const rows = [
    { month: "m", entity: "a", spend: 100, won: 50 },
    { month: "m", entity: "b", spend: 300, won: 30 },
  ]
  it("divides after adding", () => {
    const item = { id: "r", label: "", unit: "ratio" as const, num: { once: "won" }, den: { once: "spend" } }
    expect(measure(rows, item, "once")).toBeCloseTo(0.2)
  })
  it("does not divide by nothing", () => {
    expect(measure([], { id: "r", label: "", unit: "ratio", num: { once: "won" }, den: { once: "spend" } }, "once")).toBe(0)
  })
  it("finds a cell the way Python wrote it", () => {
    expect(cellIndex([4, 4, 19, 7], [3, 0, 8, 3])).toBe(((3 * 4 + 0) * 19 + 8) * 7 + 3)
  })
})
describe("words", () => {
  it("keeps a date on one line", () => expect(dayName("2027-01-24")).toBe("Jan\u00a024"))
  it("gives the change of a rate in points and of an amount in percent", () => {
    expect([changeText(0.381, 0.461, "pct"), changeText(0.42, 0.4, "pct"), changeText(100, 125, "usd"), changeText(0, 5, "count")]).toEqual(["+8.0 pts", "-2.0 pts", "+25.0%", ""])
  })
  it("calls a change steady in the unit it is measured in", () => {
    expect(change(0.944, 0.9445, "pct")).toEqual({ text: "Steady", up: true, steady: true })
    expect(change(0.944, 0.915, "pct")).toEqual({ text: "-2.9 pts", up: false, steady: false })
    expect(change(100, 100.5, "usd").steady).toBe(true)
    expect(change(0, 5, "count")).toEqual({ text: "up from 0", up: true, steady: false })
  })
  it("signs money", () => expect([signedMoney(1200), signedMoney(-90), signedMoney(0)]).toEqual(["+$1,200", "-$90", "$0"]))
  it("fills names", () => expect(fill("{leader} leads", { leader: "Google" })).toBe("Google leads"))
})
