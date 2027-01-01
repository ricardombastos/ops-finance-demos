import { describe, expect, it } from "vitest"
import { amount, change, changeText, dayName, fmt, portion, signedMoney, tick, toLimit, whole } from "./format"
import { readTest } from "./math/abtest"
import { beside, cellIndex, clearance, clearest, fill, guarded, headed, limitScale, measure, picked, places, reach, roomFor, roomy, slices, spread, subject } from "./measures"
import type { Box, Circle } from "./measures"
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
  it("knows which row a title is about: the best, unless it only names the last", () => {
    expect(["{leader} first", "Fix {last}", "{leader}, not {last}", "No names"].map((title) => subject(title, 4))).toEqual([0, 3, 0, 0])
  })
  it("puts options one step apart, or by their own value when the steps are uneven", () => {
    const options = [{ value: 1000 }, { value: 2000 }, { value: 5500 }]
    expect([places(options), places(options, "value")]).toEqual([[0, 1, 2], [1000, 2000, 5500]])
  })
  it("drops the labels that would touch and always keeps the last", () => {
    expect(roomy([0, 25, 62, 111, 160, 222], 44)).toEqual([0, 2, 3, 4, 5])
    expect(roomy([0, 100, 200], 44)).toEqual([0, 1, 2])
  })
  it("keeps a trend inside its chart, also when a value is below zero", () => {
    const [from, to] = reach([0.5, 0.1, -0.327], { op: "<", limit: 0.1 })
    expect(from).toBeLessThan(-0.327)
    expect(to).toBeGreaterThan(0.5)
    expect(reach([0.05, 0.5], { op: "<", limit: 0.1 })[0]).toBe(0) // a share that cannot be below zero starts at zero
    expect(reach([-3, -3], { op: ">", limit: -3 })[1]).toBeGreaterThan(-3)
  })
  it("puts a limit's name where the drawn line leaves room", () => {
    const rising: [number, number][] = [[0, 100], [100, 0], [200, 0]]
    const left = { left: 10, right: 70, top: 60, bottom: 74 }
    const right = { left: 140, right: 200, top: 60, bottom: 74 }
    expect(clearance(rising, left)).toBe(0) // it runs through the name
    expect(clearance(rising, right)).toBe(60)
    expect(clearance([[20, 40], [60, 40]], left)).toBe(20)
    expect(clearance([[80, 67], [200, 67]], left)).toBe(Infinity) // never above or below it
    expect(clearance([[40, 67]], left)).toBe(0) // one month is a dot
    expect(clearest([rising], [left, right])).toBe(1)
    expect(clearest([[[0, 10], [200, 10]]], [left, right])).toBe(0) // both are free, so the one asked for first
    expect(clearest([[[0, 67], [200, 50]]], [left, right])).toBe(1) // neither is free, so the better one
    expect(clearest([rising, [[140, 67], [200, 67]]], [left, right])).toBe(0)
  })
  it("says how far a value is from its limit in the value's own unit", () => {
    expect(toLimit(14755, 5000, "usd", true)).toEqual(["Past by", "$9.8K"]) // 3 times the limit is past it by 2 times
    expect(toLimit(0.924, 0.95, "pct", true)).toEqual(["Past by", "2.6 pts"])
    expect(toLimit(79, 84, "usd", false)).toEqual(["Room left", "$5"])
  })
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
describe("circles on two scales", () => {
  const place = (value: number, [from, to]: [number, number], pixels: number) => ((value - from) / (to - from)) * pixels
  it.each([
    ["spread out", [[6, 52], [18, 37], [28, 26], [53, 30]], 600],
    ["a big one at each end", [[0, 54], [1, 54]], 240],
    ["all on one value", [[5, 20], [5, 30]], 300],
    ["all at nothing", [[0, 20]], 300],
  ] as [string, [number, number][], number][])("%s: no circle is cut off", (_, points, pixels) => {
    const ends = roomFor(points, pixels)
    for (const [value, radius] of points) {
      expect(place(value, ends, pixels) - radius).toBeGreaterThan(-0.5)
      expect(place(value, ends, pixels) + radius).toBeLessThan(pixels + 0.5)
    }
  })
  const frame: Box = { left: 0, right: 600, top: 0, bottom: 300 }
  const apart = (a: Box, b: Box) => a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top
  const clear = (box: Box, { x, y, r }: Circle) => Math.hypot(Math.max(box.left - x, 0, x - box.right), Math.max(box.top - y, 0, y - box.bottom)) >= r
  it("puts a name on the right when that is free", () => {
    const [seat] = beside([{ x: 100, y: 100, r: 20, wide: 80 }], frame)
    expect(seat).toMatchObject({ left: 128, right: 208, side: "right" })
  })
  it("goes to the left at the right edge", () => expect(beside([{ x: 560, y: 100, r: 20, wide: 80 }], frame)[0]?.side).toBe("left"))
  it("never lets a name cover a circle, another name or the edge", () => {
    const crowd: Circle[] = [[225, 130, 37, 85], [318, 150, 26, 85], [258, 60, 18, 92], [566, 210, 30, 92], [300, 250, 12, 170], [330, 262, 9, 170], [20, 20, 16, 60], [590, 20, 8, 200]]
      .map(([x, y, r, wide]) => ({ x, y, r, wide }))
    const seats = beside(crowd, frame, [{ left: 0, right: 90, top: 0, bottom: 16 }])
    const shown = seats.filter((seat) => seat !== null)
    expect(shown.length).toBeGreaterThan(5)
    shown.forEach((seat, index) => {
      expect(seat.left).toBeGreaterThanOrEqual(0)
      expect(seat.right).toBeLessThanOrEqual(600)
      expect(apart(seat, { left: 0, right: 90, top: 0, bottom: 16 })).toBe(true)
      shown.slice(index + 1).forEach((other) => expect(apart(seat, other)).toBe(true))
      crowd.forEach((circle) => expect(clear(seat, circle)).toBe(true))
    })
  })
  it("leaves a name out when every side is taken", () => {
    const tight: Box = { left: 0, right: 60, top: 0, bottom: 60 }
    expect(beside([{ x: 30, y: 30, r: 25, wide: 80 }], tight)).toEqual([null])
  })
})
describe("a pie", () => {
  it("goes once round, from twelve o'clock", () => {
    const parts = slices([3, 1])
    expect(parts.map((part) => part.share)).toEqual([0.75, 0.25])
    expect(parts[0].from).toBe(0)
    expect(parts[1].from).toBe(parts[0].to)
    expect(parts[1].to).toBeCloseTo(Math.PI * 2, 10)
  })
  it("counts a part below zero as nothing, and a total of nothing as no parts", () => {
    expect(slices([2, -1]).map((part) => part.share)).toEqual([1, 0])
    expect(slices([0, 0]).map((part) => part.share)).toEqual([0, 0])
  })
  it("never calls a small part nothing, or a large one all", () => {
    expect([0.611, 0.275, 0.004, 0.997, 1, 0].map(portion)).toEqual(["61%", "28%", "<1%", ">99%", "100%", "0%"])
  })
})
describe("words that fit their place", () => {
  it("shortens a tick, and only where nothing is lost", () => {
    expect([tick(0.4, "pct"), tick(0.125, "pct"), tick(20, "usd"), tick(1500, "usd"), tick(2000, "usd"), tick(10, "rate"), tick(20, "price"), tick(2.5, "price")]).toEqual(["40%", "12.5%", "$20", "$1.5K", "$2K", "10", "$20", "$2.50"])
  })
  it("keeps a short name on one line", () => {
    expect(whole("10,000 points")).toBe("10,000\u00a0points")
    expect(whole("The long name of a depot")).toBe("The long name of a depot")
  })
  it("takes the title of the month first, then of the reading, then the one that always holds", () => {
    const title = { same: "a", fixed: "b", "2026-11-30": "c" }
    expect([headed(title, "2026-11-30", "fixed"), headed(title, "2026-10-31", "fixed"), headed(title, "2026-10-31", "raw")]).toEqual(["c", "b", "a"])
  })
})
