import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react"
import { motion } from "motion/react"
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet"
import { PortalProvider } from "@/lib/portal"
import { BLOCKS } from "./blocks"
import { SlackMessage } from "./blocks/Agent"
import { takeaway } from "./blocks/Explore"
import { Filters } from "./blocks/Filters"
import { Trend } from "./charts/Trend"
import { fmt, monthName, monthYear, shortLabel } from "./format"
import { limitScale } from "./measures"
import { Icon } from "./icons"
import { BoardProvider, useBoard } from "./state"
import type { Model, Series } from "./types"
import { Button, Choice, Mark, SPRING, Slide, save } from "./ui"

function Limits() {
  const { model, send } = useBoard()
  const [moved, setMoved] = useState<Record<string, number>>(() => Object.fromEntries(model.rules.filter((rule) => rule.limit !== rule.start).map((rule) => [rule.id, rule.limit])))
  const change = (id: string, value: number | null, done: boolean) => {
    const next = { ...moved }
    if (value === null) delete next[id]
    else next[id] = value
    setMoved(next)
    if (done) send("limits", next)
  }
  return (
    <div className="k-panel">
      <header><h3>Limits</h3>{Object.keys(moved).length > 0 && <Button onClick={() => { setMoved({}); send("limits", {}) }}>Reset</Button>}</header>
      {model.rules.map((rule) => {
        const { scale, step, max } = limitScale(rule)
        const value = moved[rule.id] ?? rule.start
        const read = (shown: number) => (Math.abs(shown / scale - rule.start) < 1e-9 ? null : shown / scale)
        return <Slide key={rule.id} label={shortLabel(rule.label)} shown={`${rule.op === "<" ? "under" : "over"} ${fmt(value, rule.unit)}`} value={value * scale} min={0} max={max} step={step}
          onChange={(shown) => change(rule.id, read(shown), false)} onDone={(shown) => change(rule.id, read(shown), true)} />
      })}
    </div>
  )
}
function Data() {
  const { model, send } = useBoard()
  const [from, setFrom] = useState(model.app.source === "CSV upload" ? "csv" : "sample")
  const [note, setNote] = useState("")
  const input = useRef<HTMLInputElement>(null)
  const names = model.tables.map((table) => `${table.name}.csv`)
  const read = async (list: FileList | null) => {
    const files = [...(list ?? [])]
    const missing = names.filter((name) => !files.some((file) => file.name === name))
    if (missing.length) return setNote(`Still needed: ${missing.join(", ")}`)
    if (files.reduce((sum, file) => sum + file.size, 0) > 6_000_000) return setNote("These files are too large for this demo.")
    setNote("Reading")
    send("files", Object.fromEntries(await Promise.all(files.map(async (file) => [file.name.replace(/\.csv$/, ""), await file.text()]))))
    send("source", "csv")
    setNote("")
  }
  return (
    <div className="k-panel">
      <header><h3>Data</h3><small>{model.app.source}</small></header>
      <Choice label="Read from" value={from} onChange={(id) => { setFrom(id); setNote(""); if (id === "sample") { send("source", "sample"); send("files", {}) } }}
        options={[{ id: "sample", label: "Sample" }, { id: "csv", label: "CSV" }, { id: "snowflake", label: "Snowflake" }]} />
      {from === "sample" && model.tables.map((table) => <p key={table.name} className="row"><b>{table.name}</b><span>{table.rows.toLocaleString("en-US")} rows</span></p>)}
      {from === "csv" && (
        <>
          <p>One file per table: {names.join(", ")}.</p>
          <input ref={input} type="file" accept=".csv,text/csv" multiple hidden onChange={(event) => read(event.target.files)} />
          <div className="row"><Button kind="primary" icon="upload" onClick={() => input.current?.click()}>Choose files</Button>
            <Button icon="download" onClick={() => model.tables.forEach((table, index) => setTimeout(() => save(`${table.name}.csv`, table.sample), index * 200))}>Templates</Button></div>
        </>
      )}
      {from === "snowflake" && <><p>The same SQL runs on Snowflake once these secrets are set. Not connected in this demo.</p><pre>{'[connections.snowflake]\naccount = "your_account"\nuser = "service_user"\nprivate_key_file = "rsa_key.p8"\nwarehouse = "ANALYTICS_WH"'}</pre></>}
      {(note || model.app.problem) && <p className="bad">{note || model.app.problem}</p>}
    </div>
  )
}
function Nav() {
  const { model, view, set, dark, toggleDark, still } = useBoard()
  const moved = model.rules.some((rule) => rule.limit !== rule.start)
  // Over the scene the strip behind the bar is only blurred. Over the page it also fades into the page's color.
  const [past, setPast] = useState(false)
  useEffect(() => {
    const hero = document.querySelector(".kit .k-hero")
    if (!hero) return setPast(true)
    const watch = new IntersectionObserver(([entry]) => setPast(!entry.isIntersecting), { rootMargin: "-90px 0px 0px 0px" })
    watch.observe(hero)
    return () => watch.disconnect()
  }, [view.page])
  return (
    <div className={`k-nav-hold ${past ? "past" : ""}`}>
      <nav className="k-nav k-glass" aria-label="Pages">
        <b className="k-name">{model.app.name}</b>
        <div className="k-tabs">
          {model.pages.map((page) => (
            <button key={page.key} type="button" aria-current={page.key === view.page ? "page" : undefined} title={page.title} onClick={() => set({ page: page.key })}>
              {page.key === view.page && <motion.span layoutId="k-tab" className="k-tab-on" transition={still ? { duration: 0 } : SPRING} />}
              <Icon name={page.icon} /><span>{page.title}</span>
            </button>
          ))}
        </div>
        <div className="k-tools">
          <button type="button" title="Search (Cmd K)" aria-label="Search" onClick={() => set({ search: true })}><Icon name="search" /></button>
          <Popover><PopoverTrigger asChild><button type="button" title="Limits" aria-label="Limits" className={moved ? "on" : ""}><Icon name="limits" /></button></PopoverTrigger><PopoverContent align="end" sideOffset={12} collisionPadding={12} className="k-pop k-pane w-[340px] rounded-[14px] bg-(--pane) p-[18px]"><Limits /></PopoverContent></Popover>
          <Popover><PopoverTrigger asChild><button type="button" title="Data" aria-label="Data" className={model.app.problem ? "on" : ""}><Icon name="data" /></button></PopoverTrigger><PopoverContent align="end" sideOffset={12} collisionPadding={12} className="k-pop k-pane w-[340px] rounded-[14px] bg-(--pane) p-[18px]"><Data /></PopoverContent></Popover>
          <button type="button" title={dark ? "Light" : "Dark"} aria-label={dark ? "Switch to light" : "Switch to dark"} onClick={(event) => toggleDark(event.currentTarget)}><Icon name={dark ? "sun" : "moon"} /></button>
        </div>
      </nav>
    </div>
  )
}
function Search() {
  const { model, view, set, toggleDark } = useBoard()
  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); event.stopPropagation(); set({ search: true }) }
    }
    addEventListener("keydown", onKey, true)
    return () => removeEventListener("keydown", onKey, true)
  }, [set])
  const go = (action: () => void) => () => { set({ search: false }); action() }
  const flags = model.runs[model.runs.length - 1].flags
  return (
    <CommandDialog open={view.search} onOpenChange={(search) => set({ search })} title="Search" description="Jump to a page, a flag or a series" className="k-search k-pane bg-(--pane) top-[14%] translate-y-0 rounded-[14px] sm:max-w-[560px]" showCloseButton={false}>
      <CommandInput placeholder="Go to a page or a flag, or filter" />
      <CommandList>
        <CommandEmpty>Nothing found</CommandEmpty>
        <CommandGroup heading="Needs attention">{flags.map((flag) => <CommandItem key={flag.id} value={`${flag.entity} ${flag.label} flag`} onSelect={go(() => set({ flag: flag.id, run: model.runs.length - 1 }))}><Mark status={flag.kind} />{flag.entity}, {shortLabel(flag.label)}</CommandItem>)}</CommandGroup>
        <CommandGroup heading="Pages">{model.pages.map((page) => <CommandItem key={page.key} value={page.title} onSelect={go(() => set({ page: page.key }))}><Icon name={page.icon} />{page.title}</CommandItem>)}</CommandGroup>
        <CommandGroup heading={`Filter by ${model.entity_label.toLowerCase()}`}>{model.entities.map((name) => <CommandItem key={name} value={`only ${name}`} onSelect={go(() => set({ page: model.pages[0].key, entity: name }))}><Icon name="limits" />Only {name}</CommandItem>)}</CommandGroup>
        <CommandGroup heading="Series">{model.series.map((item) => <CommandItem key={item.id} value={`${item.entity} ${item.label} chart`} onSelect={go(() => set({ page: "explore", series: item.id }))}><Icon name="chart" />{item.entity}, {shortLabel(item.label)}</CommandItem>)}</CommandGroup>
        <CommandGroup heading="Look"><CommandItem value="dark light theme" onSelect={go(() => toggleDark())}><Icon name="moon" />Switch light and dark</CommandItem></CommandGroup>
      </CommandList>
    </CommandDialog>
  )
}
/** A flag, told in the order a person asks: what, how bad, why, who does what. */
function FlagDrawer() {
  const { model, view, set, flag, run } = useBoard()
  const base = flag && model.series.find((item) => item.id === flag.series)
  const series: Series | null = flag && base ? { ...base, status: flag.kind, limit: flag.limit, expected: flag.expected, points: base.points.filter((point) => point[0] <= run.date) } : null
  return (
    <Sheet open={!!flag && !!series} onOpenChange={(open) => { if (!open) set({ flag: null }) }}>
      <SheetContent className="k-drawer k-pane bg-(--pane) w-full gap-4 p-7 sm:max-w-[540px]" onOpenAutoFocus={(event) => { event.preventDefault(); (event.currentTarget as HTMLElement).focus() }}>
        {flag && series && (
          <>
            <p className="k-drawer-kind"><Mark status={flag.kind} words /></p>
            <SheetTitle>{takeaway(series)}</SheetTitle>
            <SheetDescription>{flag.label}, {monthYear(series.points[series.points.length - 1][0])}</SheetDescription>
            <Trend series={series} height={210} />
            <p className="k-prose">{flag.text.split("\n").map((line) => <span key={line}>{line} </span>)}</p>
            <div className="k-todo"><Icon name="arrow" /><div><b>{flag.action}</b><small>{flag.owner}</small></div></div>
            <h3>{model.app.channel}</h3>
            <div className="k-slack one"><SlackMessage flag={flag} /><footer><span>Preview only. Nothing is sent.</span></footer></div>
            <p className="k-foot">{flag.written_by}. {model.app.fictional}.</p>
            {view.page !== "explore" && <Button icon="chart" onClick={() => set({ page: "explore", series: flag.series, flag: null })}>Open in Explore</Button>}
          </>
        )}
      </SheetContent>
    </Sheet>
  )
}
function Body() {
  const { model, view, run } = useBoard()
  const page = model.pages.find((item) => item.key === view.page) ?? model.pages[0]
  const hero = page.blocks.find((block) => block.kind === "hero")
  const rest = page.blocks.filter((block) => block.kind !== "hero")
  const Top = BLOCKS.hero
  const past = run !== model.runs[model.runs.length - 1]
  return (
    <main key={page.key}>
      {hero ? <Top block={hero} order={0} /> : <h1 className="k-title k-wrap">{page.title}</h1>}
      {hero && <div className="k-wrap k-filters-hold"><Filters /></div>}
      {model.app.problem && <p className="k-wrap k-problem"><Icon name="alert" />{model.app.problem}</p>}
      {rest.length ? (
        <div className="k-wrap k-grid">{rest.map((block, index) => { const Shape = BLOCKS[block.kind]; return Shape ? <Shape key={`${block.kind}${index}`} block={block} order={index} /> : null })}</div>
      ) : !hero && <p className="k-wrap k-empty">This screen compares {model.entity_label.toLowerCase()}s, so it needs at least two.</p>}
      <footer className="k-wrap k-end">
        <span>{[model.app.badge, model.app.fictional].filter(Boolean).join(" · ")}</span>
        {hero && past && <span>Showing the {monthName(run.date)} run</span>}
        <span>{Object.entries(model.app.links).map(([name, url]) => <a key={name} href={url} target="_blank" rel="noopener noreferrer">{name}</a>)}</span>
      </footer>
    </main>
  )
}
function Frame() {
  const { model, dark } = useBoard()
  const [root, setRoot] = useState<HTMLDivElement | null>(null)
  const style = useMemo(() => {
    const colors = dark ? model.theme.dark : model.theme.light
    const [x, y, wide, high] = model.theme.sign
    return {
      ...Object.fromEntries(Object.entries(colors).map(([name, value]) => [`--${name}`, value])),
      "--sign-x": x / 100, "--sign-y": y / 100, "--sign-w": wide / 100, "--sign-h": high / 100, "--shape": model.theme.shape, "--block": model.theme.block || undefined,
      "--card-radius": model.theme.radius, "--display": model.theme.weight, "--title": Math.max(model.theme.weight, 400), "--h1-from": model.theme.headline?.[0] ?? "var(--on-scene)", "--h1-to": model.theme.headline?.[1] ?? "var(--on-scene)", "--bar": model.theme.bar || undefined, "--on-bar": model.theme.on_bar || undefined, "--font": model.theme.font === "Archivo" ? '"Archivo Kit"' : `"${model.theme.font}"`, colorScheme: dark ? "dark" : "light",
    } as CSSProperties
  }, [dark, model.theme])
  useEffect(() => { // Archivo is inside the kit. Any other family comes from the address in the demo's config.
    if (!model.theme.font_url || document.querySelector(`link[href="${model.theme.font_url}"]`)) return
    document.head.append(Object.assign(document.createElement("link"), { rel: "stylesheet", href: model.theme.font_url }))
  }, [model.theme.font_url])
  return (
    <div className={`kit ${dark ? "dark" : ""}`} style={style} data-titles={model.theme.titles} data-corners={model.theme.corners} data-thin={model.theme.weight < 500 || undefined} data-bar={model.theme.bar ? "" : undefined} ref={setRoot}>
      <PortalProvider value={root}>
        <Nav /><Body /><FlagDrawer /><Search />
      </PortalProvider>
    </div>
  )
}
export function App({ model, send }: { model: Model; send: (name: string, value: unknown) => void }) {
  return <BoardProvider model={model} send={send}><Frame /></BoardProvider>
}
