import { type ReactNode, useId } from "react"
import { motion } from "motion/react"
import { Slider as BaseSlider } from "@/components/ui/slider"
import { Icon } from "./icons"
import { useBoard } from "./state"
import type { Status } from "./types"

export const SPRING = { type: "spring", stiffness: 380, damping: 36, mass: 0.9 } as const
/** For a mark whose place or size is a value: it goes straight there and never past it, as a spring can. */
export const GLIDE = { duration: 0.3, ease: "easeInOut" } as const

/** A tile arrives once, when its page opens. After Magic UI's blur-fade; never tied to scrolling. */
export function Tile({ children, order = 0, className = "", span = 12, bare = false }: {
  children: ReactNode; order?: number; className?: string; span?: number; bare?: boolean
}) {
  const { still } = useBoard()
  return (
    <motion.section className={`${bare ? "" : "k-tile"} k-span-${span} ${className}`} initial={still ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28, delay: Math.min(order * 0.05, 0.2), ease: "easeOut" }}>
      {children}
    </motion.section>
  )
}
export function Head({ title, sub, children }: { title: ReactNode; sub?: ReactNode; children?: ReactNode }) {
  return (
    <header className="k-head">
      <div><h2>{title}</h2>{sub && <p>{sub}</p>}</div>
      {children && <div className="k-head-side">{children}</div>}
    </header>
  )
}
/** The verdict: a solid mark that is seen first, the word, and one line on why. */
export function Call({ tone, name, text, children }: { tone: string; name: string; text: ReactNode; children?: ReactNode }) {
  return (
    <header className={`k-call ${tone}`}>
      <i><Icon name={tone === "go" ? "check" : tone === "wait" ? "clock" : "close"} size={22} /></i>
      <div><h2>{name}</h2><p>{text}</p></div>
      {children && <div className="k-head-side">{children}</div>}
    </header>
  )
}
/** One choice out of a few. The filled square slides to the picked one. */
export function Choice({ options, value, onChange, label }: {
  options: { id: string; label: string }[]; value: string; onChange: (id: string) => void; label: string
}) {
  const id = useId()
  const { still } = useBoard()
  return (
    <div className="k-choice" role="group" aria-label={label}>
      {options.map((option) => (
        <button key={option.id} type="button" aria-pressed={option.id === value} onClick={() => onChange(option.id)}>
          {option.id === value && <motion.span layoutId={id} className="k-choice-on" transition={still ? { duration: 0 } : SPRING} />}
          <span>{option.label}</span>
        </button>
      ))}
    </div>
  )
}
export function Slide({ label, shown, value, min, max, step, onChange, onDone, note }: {
  label: string; shown: string; value: number; min: number; max: number; step: number
  onChange: (value: number) => void; onDone?: (value: number) => void; note?: string
}) {
  return (
    <div className="k-slide">
      <div><span>{label}</span><b>{shown}</b></div>
      <BaseSlider aria-label={label} aria-valuetext={shown} value={[value]} min={min} max={max} step={step}
        onValueChange={([next]) => onChange(next)} onValueCommit={([next]) => onDone?.(next)} />
      {note && <small>{note}</small>}
    </div>
  )
}
export const WORDS: Record<Status, string> = { now: "Past limit", forecast: "At this rate", ok: "Within limit" }
export function Mark({ status, words = false }: { status: Status; words?: boolean }) {
  return (
    <span className={`k-mark ${status}`} title={WORDS[status]}>
      <Icon name={status === "now" ? "alert" : status === "forecast" ? "clock" : "check"} />
      {words ? <span>{WORDS[status]}</span> : <span className="k-sr">{WORDS[status]}</span>}
    </span>
  )
}
export function Button({ icon, children, onClick, kind = "", disabled, title }: {
  icon?: string; children?: ReactNode; onClick?: (event: React.MouseEvent<HTMLButtonElement>) => void; kind?: string; disabled?: boolean; title?: string
}) {
  return (
    <button type="button" className={`k-button ${kind}`} onClick={onClick} disabled={disabled} title={title} aria-label={title}>
      {icon && <Icon name={icon} />}{children && <span>{children}</span>}
    </button>
  )
}
export function save(name: string, text: string, type = "text/csv") {
  const link = document.createElement("a")
  link.href = URL.createObjectURL(new Blob([text], { type }))
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
