import { fmt, money } from "../format"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block, Unit } from "../types"
import { Button, Head, Tile } from "../ui"

type Tone = "go" | "wait" | "stop"
interface Row { name: string; status: string; tone: Tone; values: number[] }

const MARK = { go: ["check", "ok"], wait: ["clock", "forecast"], stop: ["alert", "now"] } as const

/** A few rows of figures and a total. The last column is the one to look at, so it is colored where it is not zero. */
export function Table({ block, order }: { block: Block; order: number }) {
  const { set } = useBoard()
  const rows = block.rows as Row[]
  const exact = (value: number) => (block.unit === "usd" ? money(value) : fmt(value, block.unit as Unit))
  const cells = (values: number[]) => values.map((value, index) => <td key={index} className={index === values.length - 1 ? (value ? "hot" : "none") : ""}>{exact(value)}</td>)
  return (
    <Tile span={block.span} order={order}>
      <Head title={block.title} sub={block.sub}>
        {block.go && <Button icon="next" kind="primary" onClick={() => set({ page: block.go.page })}>{block.go.label}</Button>}
      </Head>
      <table className="k-rows">
        <thead><tr>{(block.columns as string[]).map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name}>
              <th scope="row"><span className={`k-mark ${MARK[row.tone][1]}`}><Icon name={MARK[row.tone][0]} /></span><span>{row.name}<small>{row.status}</small></span></th>
              {cells(row.values)}
            </tr>
          ))}
        </tbody>
        <tfoot><tr><th scope="row">Total</th>{cells(rows[0].values.map((_, index) => rows.reduce((sum, row) => sum + row.values[index], 0)))}</tr></tfoot>
      </table>
    </Tile>
  )
}
