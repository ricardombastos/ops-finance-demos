import { useState } from "react"
import { Spark } from "../charts/Spark"
import { Trend } from "../charts/Trend"
import { changeText, dayName, fmt, monthName, monthYear, shortLabel } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Series } from "../types"
import { Button, Choice, Mark, Tile, save } from "../ui"

export function takeaway(series: Series): string {
  const word = series.op === ">" ? "limit" : "floor"
  const limit = fmt(series.limit, series.unit)
  if (series.status === "now") return `${series.entity} is past its ${limit} ${word}`
  if (series.status === "forecast") return `${series.entity} reaches its ${limit} ${word} around ${dayName(series.expected!)}`
  return `${series.entity} is within its ${limit} ${word}`
}
/** Every tracked series on the left, the picked one on the right. */
export function Explore({ block, order }: { block: Block; order: number }) {
  const { model, view, set, still } = useBoard()
  const [mode, setMode] = useState("chart")
  const picked = model.series.find((item) => item.id === view.series) ?? model.series[0]
  if (!picked) return null
  const room = picked.headroom
  const flag = model.runs[model.runs.length - 1].flags.find((item) => item.series === picked.id)
  const facts: [string, string][] = [
    ["Now", fmt(picked.points[picked.points.length - 1][1], picked.unit)],
    [picked.op === ">" ? "Limit" : "Floor", fmt(picked.limit, picked.unit)],
    [room < 0 ? "Past by" : "Room left", room < -1 ? `${(1 - room).toFixed(0)}x limit` : `${Math.abs(room * 100).toFixed(0)}%`],
    ...(flag ? [] : [["Owner", picked.owner] as [string, string]]), // with a flag, the owner stands beside the action
  ]
  const file = () => save(`${picked.id.replace(/\W+/g, "-").toLowerCase()}.csv`, `month,value\n${picked.points.map((point) => point.join(",")).join("\n")}\n`)
  return (
    <>
      <Tile span={4} order={order} className="k-list">
        {model.rules.map((rule) => (
          <div key={rule.id}>
            <h3>{shortLabel(rule.label)}</h3>
            {model.series.filter((item) => item.rule === rule.id).map((item) => (
              <button key={item.id} type="button" aria-pressed={item.id === picked.id} onClick={() => { set({ series: item.id }); if (matchMedia("(max-width: 960px)").matches) document.querySelector(".k-detail")?.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" }) }}>
                <Mark status={item.status} /><span>{item.entity}</span>
                <Spark values={item.points.map((point) => point[1])} width={60} tone={item.status} />
                <b>{fmt(item.points[item.points.length - 1][1], item.unit)}</b>
              </button>
            ))}
          </div>
        ))}
      </Tile>
      <Tile span={8} order={order + 1} className="k-detail">
        <header className="k-head">
          <div><h2>{takeaway(picked)}</h2><p>{picked.label}</p></div>
          <div className="k-head-side">
            <Choice label="Show as" value={mode} onChange={setMode} options={[{ id: "chart", label: "Chart" }, { id: "table", label: "Table" }]} />
            <Button kind="icon" icon="download" title="Download as CSV" onClick={file} />
          </div>
        </header>
        {mode === "chart" ? <Trend series={picked} height={320} /> : (
          <div className="k-scroll"><table className="k-table"><thead><tr><th>Month</th><th>Value</th><th>Change</th></tr></thead><tbody>
            {[...picked.points].reverse().map((point, index, all) => {
              const before = all[index + 1]
              return <tr key={point[0]}><td>{monthYear(point[0])}</td><td>{fmt(point[1], picked.unit)}</td><td>{before ? changeText(before[1], point[1], picked.unit) : ""}</td></tr>
            })}
          </tbody></table></div>
        )}
        <dl className="k-facts">{facts.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
        {flag && (
          <>
            <p className="k-prose">{flag.text.replace("\n", " ")}</p>
            <div className="k-todo"><Icon name="arrow" /><div><b>{flag.action}</b><small>{flag.owner}</small></div></div>
          </>
        )}
        <p className="k-foot">{model.app.fictional}, {monthName(picked.points[0][0])} {picked.points[0][0].slice(0, 4)} to {monthName(picked.points[picked.points.length - 1][0])} {picked.points[picked.points.length - 1][0].slice(0, 4)}</p>
      </Tile>
    </>
  )
}
