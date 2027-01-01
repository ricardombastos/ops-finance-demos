/** The one contract between Python and the kit. engine/bi.py writes it, every block reads it. */
export type Unit = "pct" | "usd" | "ratio" | "days" | "weeks" | "count" | "rate" | "price"
export type Status = "now" | "forecast" | "ok"
export type Fact = { month: string; entity: string } & Record<string, number | string>

export interface Measure {
  id: string
  label: string
  unit: Unit
  num: Record<string, string>
  den?: Record<string, string>
  good?: "up" | "down"
}
export interface Flag {
  id: string
  series: string
  rule: string
  entity: string
  label: string
  kind: "now" | "forecast"
  severity: "high" | "medium" | "watch"
  unit: Unit
  op: ">" | "<"
  actual: number
  limit: number
  expected: string | null
  text: string
  action: string
  owner: string
  written_by: string
  slack: { channel: string; blocks: any[] }
}
export interface Run {
  date: string
  month: string
  checked: number
  flags: Flag[]
  new: string[]
  cleared: string[]
  crossed: string[]
}
export interface Rule {
  id: string
  label: string
  unit: Unit
  op: ">" | "<"
  word: string
  limit: number
  start: number
  owner: string
  action: string
  entity_label: string
}
export interface Series {
  id: string
  rule: string
  label: string
  entity: string
  unit: Unit
  op: ">" | "<"
  limit: number
  status: Status
  headroom: number
  expected: string | null
  owner: string
  points: [string, number][]
}
export interface Block {
  kind: string
  span: number
  [prop: string]: any
}
/** One input of a what-if. */
export interface Axis {
  id: string
  label: string
  control: "choice" | "slider"
  options: { value: any; label: string; short?: string }[]
  default: number
  swaps_with?: string
}
export interface Page {
  key: string
  title: string
  icon: string
  blocks: Block[]
}
export interface Model {
  app: {
    name: string
    badge: string
    fictional: string
    subtitle: string
    about: string
    links: Record<string, string>
    as_of: string
    channel: string
    bot: string
    source: string
    problem: string
  }
  theme: { light: Record<string, string>; dark: Record<string, string>; scene: string; scene_dark: string; bar: string; on_bar: string; block: string; sign: [number, number, number, number]; shape: number; font: string; font_url: string; titles: "wide" | "plain"; radius: string; corners: "round" | "square"; weight: number; headline: [string, string] | null }
  months: string[]
  facts: Fact[]
  measures: Measure[]
  entities: string[]
  entity_label: string
  focus: string // the entity the page is about, or ""
  shades: Record<"light" | "dark", Record<string, [fill: string, ink: string]>>
  readings: { id: string; label: string }[]
  rules: Rule[]
  series: Series[]
  runs: Run[]
  log: [string, string][]
  tables: { name: string; columns: string[]; rows: number; sample: string }[]
  sql: Record<string, string>
  research: {
    intro: string
    closing: string
    groups: { title: string; items: Record<"driver" | "kind" | "text" | "source" | "url" | "date" | "used_for", string>[] }[]
  }
  pages: Page[]
}
