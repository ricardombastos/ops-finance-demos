import { useState } from "react"
import { scaleLinear } from "d3-scale"
import { area, line } from "d3-shape"
import { useWidth } from "../charts/useWidth"
import { commas, signedPct } from "../format"
import { Icon } from "../icons"
import { readTest, type AbInput } from "../math/abtest"
import type { Block } from "../types"
import { Choice, Head, Slide, Tile } from "../ui"

const chance = (value: number) => (value < 0.001 ? "<0.1%" : `${(value * 100).toFixed(1)}%`)
const TONE: Record<string, string> = { "Ship B": "go", "Keep A": "stop", "No winner": "wait", "Keep running": "wait", "Fix the split": "stop" }

function why(test: AbInput, lift: number) {
  const read = readTest(test, lift)
  const share = test.visitors_a / (test.visitors_a + test.visitors_b)
  const short = Math.max(read.needed - Math.min(test.visitors_a, test.visitors_b), 0)
  const often = chance(read.chance).replace("<", "less than ")
  return {
    "Fix the split": `Version A got ${(share * 100).toFixed(1)}% of visitors when it should get half. A fair split would almost never land there, so some visitors are missing.`,
    "Keep running": `Each side needs ${commas(short)} more visitors to see a ${(lift * 100).toFixed(0)}% lift. ${read.chance < 0.05 ? "The lead looks real today, but early leads often shrink." : "There is no clear lead yet."}`,
    "No winner": `The test is big enough to catch a ${(lift * 100).toFixed(0)}% lift and did not find one. Pick the version that is easier to run.`,
    "Ship B": `The split is fair and the test is big enough. Luck alone would give a gap this wide ${often} of the time.`,
    "Keep A": `The split is fair, the test is big enough, and B does worse. Luck alone would give a gap this wide ${often} of the time.`,
  }[read.verdict]
}
/** Where each version's true rate probably sits. The less the hills overlap, the surer the result. */
function Hills({ test }: { test: AbInput }) {
  const [ref, width] = useWidth<HTMLDivElement>()
  const height = 190
  const sides = [{ name: "A", rate: test.rate_a, visitors: test.visitors_a }, { name: "B", rate: test.rate_b, visitors: test.visitors_b }]
    .map((side) => ({ ...side, sd: Math.sqrt((side.rate * (1 - side.rate)) / side.visitors) }))
  const low = Math.min(...sides.map((side) => side.rate - 4 * side.sd))
  const high = Math.max(...sides.map((side) => side.rate + 4 * side.sd))
  const x = scaleLinear([low, high], [8, width - 8])
  const peak = Math.max(...sides.map((side) => 1 / side.sd))
  const y = scaleLinear([0, peak], [height - 26, 30])
  const steps = Array.from({ length: 121 }, (_, index) => low + ((high - low) * index) / 120)
  const near = Math.abs(x(sides[0].rate) - x(sides[1].rate)) < 92
  return (
    <div ref={ref}>
      <svg className="k-hills" width={width} height={height} role="img" aria-label={`A signs up ${(test.rate_a * 100).toFixed(1)}%, B ${(test.rate_b * 100).toFixed(1)}%`}>
        {sides.map((side) => {
          const tall = (at: number) => y(Math.exp(-(((at - side.rate) / side.sd) ** 2) / 2) / side.sd)
          const first = side.rate <= sides[side.name === "A" ? 1 : 0].rate
          return (
            <g key={side.name} className={side.name}>
              <path className="fill" d={area<number>().x(x).y0(y(0)).y1(tall)(steps) ?? ""} />
              <path className="edge" d={line<number>().x(x).y(tall)(steps) ?? ""} />
              <text x={x(side.rate) + (near ? (first ? -6 : 6) : 0)} y={near ? 14 : tall(side.rate) - 10} textAnchor={near ? (first ? "end" : "start") : "middle"}>{side.name} {(side.rate * 100).toFixed(1)}%</text>
            </g>
          )
        })}
        <line className="k-zero" x1={0} x2={width} y1={y(0)} y2={y(0)} />
        {x.ticks(Math.max(Math.floor(width / 110), 2)).filter((tick) => x(tick) > 20 && x(tick) < width - 20).map((tick) => <text key={tick} className="k-tick" x={x(tick)} y={height - 7} textAnchor="middle">{(tick * 100).toFixed(1)}%</text>)}
      </svg>
    </div>
  )
}
export function AbTest({ block, order }: { block: Block; order: number }) {
  const presets = block.presets as { name: string; a: number; b: number; rate_a: number; rate_b: number }[]
  const load = (index: number): AbInput => ({ visitors_a: presets[index].a, visitors_b: presets[index].b, rate_a: presets[index].rate_a, rate_b: presets[index].rate_b })
  const [preset, setPreset] = useState(0)
  const [test, setTest] = useState(() => load(0))
  const [lift, setLift] = useState(0.1)
  const read = readTest(test, lift)
  const fair = read.verdict !== "Fix the split"
  const least = Math.min(test.visitors_a, test.visitors_b)
  const enough = least >= read.needed
  const sure = read.chance < 0.05
  const checks = [
    { ask: "Fair split?", found: `${commas(test.visitors_a)} and ${commas(test.visitors_b)}`, ok: fair, word: fair ? "Pass" : "Fail" },
    { ask: "Big enough?", found: `${commas(least)} of ${commas(read.needed)}`, ok: enough, word: enough ? "Pass" : "Not yet", late: !fair },
    { ask: "More than luck?", found: `${chance(read.chance)} chance`, ok: sure, word: sure ? "Pass" : "Not shown", late: !fair || !enough },
  ]
  const slide = (key: keyof AbInput, name: string, rate = false) => (
    <Slide label={name} shown={rate ? `${(test[key] * 100).toFixed(1)}%` : commas(test[key])} value={rate ? Math.round(test[key] * 1000) : test[key]} min={rate ? 10 : 500} max={rate ? 400 : 40_000} step={rate ? 1 : 10}
      onChange={(next) => setTest((old) => ({ ...old, [key]: rate ? next / 1000 : next }))} />
  )
  return (
    <>
      <Tile span={4} order={order} className="k-inputs">
        <div><h3>Example</h3><Choice label="Example" value={String(preset)} onChange={(id) => { setPreset(Number(id)); setTest(load(Number(id))) }} options={presets.map((item, index) => ({ id: String(index), label: item.name }))} /></div>
        {slide("visitors_a", "Visitors, A")}{slide("visitors_b", "Visitors, B")}{slide("rate_a", `${block.version_label}, A`, true)}{slide("rate_b", `${block.version_label}, B`, true)}
        <Slide label="Smallest lift worth having" shown={`${(lift * 100).toFixed(0)}%`} value={Math.round(lift * 100)} min={3} max={30} step={1} onChange={(next) => setLift(next / 100)} />
      </Tile>
      <Tile span={8} order={order + 1} className="k-answer">
        <header className={`k-call ${TONE[read.verdict]}`}><Icon name={TONE[read.verdict] === "go" ? "check" : TONE[read.verdict] === "wait" ? "clock" : "alert"} size={22} /><div><h2>{read.verdict}</h2><p>{why(test, lift)}</p></div></header>
        <ol className="k-checks">{checks.map((check) => <li key={check.ask} className={check.late ? "late" : check.ok ? "ok" : "no"}><Icon name={check.ok ? "check" : "close"} /><div><b>{check.ask}</b><small>{check.found}</small></div><span>{check.late ? "Waits" : check.word}</span></li>)}</ol>
        <h3>Where each true rate probably sits</h3>
        <Hills test={test} />
        <dl className="k-facts wide"><div><dt>B against A</dt><dd>{signedPct(read.lift, 1)}</dd></div><div><dt>95% range, points</dt><dd>{(read.low * 100).toFixed(1)} to {(read.high * 100).toFixed(1)}</dd></div></dl>
      </Tile>
      <Tile span={12} order={order + 2}><Head title="How it is worked out" />
        <ul className="k-bullets two">
          <li>Fair split: a chi-square test against half and half. Under a 0.1% chance is treated as a fault.</li>
          <li>Big enough: visitors needed to catch the smallest lift four times out of five, at 95% confidence.</li>
          <li>More than luck: a two-sided test on the two rates.</li>
          <li>Set the smallest lift before the test starts. Changing it after seeing the result defeats the check.</li>
        </ul>
      </Tile>
    </>
  )
}
