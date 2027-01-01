import { useState } from "react"
import { arc } from "d3-shape"
import { useTween } from "../charts/useTween"
import { useWidth } from "../charts/useWidth"
import { fmt, inline, monthName, portion } from "../format"
import { fill, headed, measure, pick, ranked, slices } from "../measures"
import { useBoard } from "../state"
import type { Block, Measure } from "../types"
import { Head, Tile } from "../ui"

/** One total as a circle. Every part says its share: on itself when there is room, or else just outside. */
function Disc({ item, names, about, r }: { item: Measure; names: string[]; about: string; r: number }) {
  const { model, view, set, month, still, dark } = useBoard()
  const [over, setOver] = useState<number | null>(null)
  const shades = model.shades[dark ? "dark" : "light"]
  const amounts = names.map((name) => measure(pick(model, month, name), item, view.reading))
  const parts = slices(amounts)
  const now = useTween(parts.flatMap((part) => [part.from, part.to]), still)
  const wedge = arc<number>().innerRadius(0).outerRadius(r).startAngle((index) => now[index * 2]).endAngle((index) => now[index * 2 + 1])
  const spot = (index: number, far: number): [number, number] => {
    const middle = (now[index * 2] + now[index * 2 + 1]) / 2
    return [Math.sin(middle) * far, -Math.cos(middle) * far]
  }
  const inside = parts.map((part) => part.share * Math.PI * 2 * r * 0.64 >= 30)
  const outer: [number, number][] = []
  const half = r + 20
  return (
    <figure onPointerLeave={() => setOver(null)}>
      <svg width={half * 2} height={half * 2} viewBox={`${-half} ${-half} ${half * 2} ${half * 2}`} role="img" aria-label={`${item.label}: ${names.map((name, index) => `${name} ${portion(parts[index].share)}`).join(", ")}`}>
        {names.map((name, index) => parts[index].share > 0 && (
          <path key={name} d={wedge(index) ?? ""} style={{ fill: shades[name][0] }} className={view.entity && view.entity !== name ? "off" : ""}
            onPointerEnter={() => setOver(index)} onClick={() => set({ entity: view.entity === name ? null : name })} />
        ))}
        {names.map((name, index) => {
          if (!parts[index].share) return null
          const [left, top] = spot(index, inside[index] ? r * (parts[index].share > 0.99 ? 0 : 0.62) : r + 12)
          if (!inside[index]) { // small parts side by side: the names that would run into each other are left to the pointer
            if (outer.some((other) => Math.hypot(other[0] - left, other[1] - top) < 26)) return null
            outer.push([left, top])
          }
          const faded = view.entity && view.entity !== name // a faded slice is close to the tile, so its figure is in the color of text
          return <text key={name} x={left} y={top} className={name === about && inside[index] ? (r < 72 ? "lead small" : "lead") : ""} style={{ fill: inside[index] && !faded ? shades[name][1] : undefined }}>{portion(parts[index].share)}</text>
        })}
      </svg>
      <figcaption><b>{item.label}</b><small>{fmt(amounts.reduce((sum, amount) => sum + Math.max(amount, 0), 0), item.unit)}</small></figcaption>
      {over !== null && (
        <div className="k-tip" style={{ left: half + spot(over, r * 0.62)[0], top: Math.max(half + spot(over, r * 0.62)[1] - 66, -30) }}>
          <b>{names[over]}</b><span>{portion(parts[over].share)}, {fmt(amounts[over], item.unit)}</span>
        </div>
      )}
    </figure>
  )
}

/** How one total splits up, and a second total beside it. The same color is the same entity in both, and the title is about one of them. */
export function Pie({ block, order }: { block: Block; order: number }) {
  const { model, view, set, month, dark } = useBoard()
  const [ref, width] = useWidth<HTMLDivElement>()
  const wholes = [block.measure, block.against].filter(Boolean).map((id: string) => model.measures.find((item) => item.id === id)!)
  const about = view.entity ?? (model.focus || ranked(model, { ...wholes[0], good: undefined }, month, view.reading)[0].entity)
  // The one the page is about starts at twelve o'clock, then the others from deep to pale. Nobody changes place with the month.
  const names = [...(model.focus ? [model.focus] : []), ...model.entities.filter((name) => name !== model.focus).reverse()]
  const shares = wholes.map((item) => slices(names.map((name) => measure(pick(model, month, name), item, view.reading))))
  const say = (index: number, name: string) => (shares[index] ? portion(shares[index][names.indexOf(name)].share) : "")
  const r = Math.min(Math.max((width / wholes.length - 8) / 2 - 20, 48), wholes.length > 1 ? 88 : 112)
  return (
    <Tile span={block.span} order={order} className="k-pie">
      <Head title={fill(headed(block.title, month, view.reading), { name: about, share: say(0, about), against: say(1, about) })} sub={`${about}, ${monthName(month)}`} />
      <div className="k-pies" ref={ref}>{wholes.map((item) => <Disc key={item.id} item={item} names={names} about={about} r={r} />)}</div>
      <div className="k-pie-key">
        {names.map((name) => (
          <button key={name} type="button" aria-pressed={view.entity === name} aria-label={`${name}: ${wholes.map((item, index) => `${say(index, name)} of ${inline(item.label)}`).join(", ")}`}
            onClick={() => set({ entity: view.entity === name ? null : name })}><i style={{ background: model.shades[dark ? "dark" : "light"][name][0] }} />{name}</button>
        ))}
      </div>
    </Tile>
  )
}
