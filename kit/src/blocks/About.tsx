import { useState } from "react"
import { Icon } from "../icons"
import { useBoard } from "../state"
import type { Block } from "../types"
import { Button, Head, Tile } from "../ui"

export function Sources({ block, order }: { block: Block; order: number }) {
  const { model } = useBoard()
  const { research, app } = model
  const [open, setOpen] = useState(0)
  return (
    <Tile span={block.span} order={order}>
      <Head title="What it is based on" sub={research.intro} />
      <div className="k-sources">
        {research.groups.map((group, index) => (
          <section key={group.title}>
            <button type="button" aria-expanded={open === index} onClick={() => setOpen(open === index ? -1 : index)}><span>{group.title}</span><small>{group.items.length}</small><Icon name="next" /></button>
            {open === index && group.items.map((item) => (
              <article key={item.driver}>
                <h4>{item.driver}</h4><p>{item.text}</p>
                <small>{item.kind === "fact" ? "Fact" : "My inference"}. {item.url ? <><a href={item.url} target="_blank" rel="noopener noreferrer">{item.source}</a>, {item.date}.</> : ""} {item.used_for}</small>
              </article>
            ))}
          </section>
        ))}
      </div>
      <p className="k-prose">{research.closing}</p>
      {app.about && <p className="k-prose">{app.about}</p>}
      <p className="k-links">{Object.entries(app.links).map(([name, url]) => <a key={name} href={url} target="_blank" rel="noopener noreferrer">{name}<Icon name="arrow" size={14} /></a>)}</p>
    </Tile>
  )
}
export function Code({ block, order }: { block: Block; order: number }) {
  const { model } = useBoard()
  const names = Object.keys(model.sql)
  const [name, setName] = useState(names[0])
  const [copied, setCopied] = useState("")
  return (
    <Tile span={block.span} order={order} className="k-code">
      <Head title="The SQL behind it" sub="Written for Snowflake, tested on DuckDB">
        <Button icon={copied === name ? "check" : "copy"} onClick={() => { navigator.clipboard?.writeText(model.sql[name]); setCopied(name) }}>{copied === name ? "Copied" : "Copy"}</Button>
      </Head>
      <div className="k-files">{names.map((item) => <button key={item} type="button" aria-pressed={item === name} onClick={() => setName(item)}>{item}</button>)}</div>
      <pre tabIndex={0}>{model.sql[name]}</pre>
    </Tile>
  )
}
