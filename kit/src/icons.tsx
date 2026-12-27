import {
  AlertTriangle, ArrowRight, BadgeDollarSign, BookOpen, Bot, Check, ChevronRight, Clock, Copy, Database, Download, FlaskConical, Hash,
  House, Info, LineChart, Moon, MousePointerClick, Pause, PanelTop, Play, Search, SlidersHorizontal, Sun, Table2, Tag, Upload, UserCheck, X,
  type LucideIcon,
} from "lucide-react"

/** One set, one stroke, one size. Python refers to these by name. */
const ICONS = {
  alert: AlertTriangle, arrow: ArrowRight, budget: BadgeDollarSign, book: BookOpen, agent: Bot, check: Check, next: ChevronRight, clock: Clock,
  copy: Copy, data: Database, download: Download, test: FlaskConical, hash: Hash, home: House, info: Info, chart: LineChart, moon: Moon,
  click: MousePointerClick, pause: Pause, page: PanelTop, play: Play, search: Search, limits: SlidersHorizontal, sun: Sun, table: Table2,
  tag: Tag, upload: Upload, product: UserCheck, close: X,
} satisfies Record<string, LucideIcon>

export function Icon({ name, size = 16 }: { name: string; size?: number }) {
  const Shape = (ICONS as Record<string, LucideIcon>)[name] ?? Info
  return <Shape size={size} strokeWidth={1.5} aria-hidden />
}
