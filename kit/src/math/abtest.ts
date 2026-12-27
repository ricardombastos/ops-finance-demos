/** A port of read_test() in engine/abtest.py, so the sliders answer at once. parity.json proves both agree. */
export interface AbInput {
  visitors_a: number
  visitors_b: number
  rate_a: number
  rate_b: number
}
export interface AbReading {
  split_chance: number
  lift: number
  low: number
  high: number
  chance: number
  needed: number
  verdict: "Fix the split" | "Keep running" | "No winner" | "Ship B" | "Keep A"
}
const Z_95 = 1.959964
const Z_POWER_80 = 0.841621
const BROKEN_SPLIT = 0.001

/** Complementary error function, continued fraction and series, good to about 1e-12. */
export function erfc(x: number): number {
  if (x < 0) return 2 - erfc(-x)
  if (x < 2.5) {
    let term = x
    let sum = x
    for (let n = 1; n < 200; n++) {
      term *= (-x * x) / n
      const add = term / (2 * n + 1)
      sum += add
      if (Math.abs(add) < 1e-17) break
    }
    return 1 - (2 / Math.sqrt(Math.PI)) * sum
  }
  let fraction = 0
  for (let k = 80; k > 0; k--) fraction = k / 2 / (x + fraction)
  return Math.exp(-x * x) / Math.sqrt(Math.PI) / (x + fraction)
}

export function visitorsNeeded(rate: number, lift: number): number {
  const other = rate * (1 + lift)
  const spread = rate * (1 - rate) + other * (1 - other)
  return Math.ceil(((Z_95 + Z_POWER_80) ** 2 * spread) / (other - rate) ** 2)
}
/** Python's round(): halves go to the even number. */
const roundEven = (value: number) => {
  const low = Math.floor(value)
  const rest = value - low
  return rest < 0.5 ? low : rest > 0.5 ? low + 1 : low % 2 === 0 ? low : low + 1
}

export function readTest(test: AbInput, smallestLift: number): AbReading {
  const a = test.visitors_a
  const b = test.visitors_b
  const yesA = roundEven(a * test.rate_a)
  const yesB = roundEven(b * test.rate_b)
  const rateA = yesA / a
  const rateB = yesB / b
  const split_chance = erfc(Math.sqrt((a - b) ** 2 / (a + b) / 2))
  const pooled = (yesA + yesB) / (a + b)
  const z = (rateB - rateA) / Math.sqrt(pooled * (1 - pooled) * (1 / a + 1 / b))
  const chance = erfc(Math.abs(z) / Math.SQRT2)
  const half = Z_95 * Math.sqrt((rateA * (1 - rateA)) / a + (rateB * (1 - rateB)) / b)
  const needed = visitorsNeeded(rateA, smallestLift)
  const verdict =
    split_chance < BROKEN_SPLIT
      ? "Fix the split"
      : Math.min(a, b) < needed
        ? "Keep running"
        : chance >= 0.05
          ? "No winner"
          : rateB > rateA
            ? "Ship B"
            : "Keep A"
  return { split_chance, lift: rateB / rateA - 1, low: rateB - rateA - half, high: rateB - rateA + half, chance, needed, verdict }
}
