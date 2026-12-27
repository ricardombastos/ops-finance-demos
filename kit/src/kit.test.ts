import { describe, expect, it } from "vitest"
import { changeText, dayName, fmt, signedMoney } from "./format"
import { readTest } from "./math/abtest"
import { cellIndex, fill, guarded, measure } from "./measures"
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
  it("signs money", () => expect([signedMoney(1200), signedMoney(-90), signedMoney(0)]).toEqual(["+$1,200", "-$90", "$0"]))
  it("fills names", () => expect(fill("{leader} leads", { leader: "Google" })).toBe("Google leads"))
})
