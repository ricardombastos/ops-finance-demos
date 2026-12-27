import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react"
import { useReducedMotion } from "motion/react"
import { flushSync } from "react-dom"
import type { Flag, Model, Run } from "./types"

export interface View {
  page: string
  run: number
  entity: string | null
  reading: string
  series: string
  flag: string | null
  search: boolean
}
interface Board {
  model: Model
  view: View
  set: (change: Partial<View>) => void
  run: Run
  month: string
  flag: Flag | null
  dark: boolean
  toggleDark: (from?: HTMLElement | null) => void
  send: (name: string, value: unknown) => void
  still: boolean
  slack: Record<string, string>
  answer: (id: string, status: string | null) => void
}
const Context = createContext<Board | null>(null)
export const useBoard = () => {
  const board = useContext(Context)
  if (!board) throw new Error("useBoard needs a Board above it")
  return board
}
const fromHash = (model: Model) => {
  const key = typeof location === "undefined" ? "" : location.hash.slice(1)
  return model.pages.some((page) => page.key === key) ? key : model.pages[0].key
}

export function BoardProvider({ model, send, children }: { model: Model; send: Board["send"]; children: ReactNode }) {
  const [view, setView] = useState<View>(() => ({
    page: fromHash(model),
    run: model.runs.length - 1,
    entity: null,
    reading: model.readings[model.readings.length - 1].id,
    series: model.series[0]?.id ?? "",
    flag: null,
    search: false,
  }))
  const [dark, setDark] = useState(false)
  const [slack, setSlack] = useState<Record<string, string>>({})
  const still = !!useReducedMotion()

  const set = useCallback((change: Partial<View>) => {
    setView((old) => ({ ...old, ...change }))
    if (change.page) {
      history.replaceState(null, "", `#${change.page}`)
      document.querySelector('[data-testid="stMain"]')?.scrollTo({ top: 0 })
      window.scrollTo({ top: 0 })
    }
  }, [])
  useEffect(() => {
    const onHash = () => setView((old) => ({ ...old, page: fromHash(model) }))
    addEventListener("hashchange", onHash)
    return () => removeEventListener("hashchange", onHash)
  }, [model])

  // The spreading circle is Magic UI's animated theme toggler, trimmed to the one shape used here.
  const toggleDark = useCallback(
    (from?: HTMLElement | null) => {
      const flip = () => flushSync(() => setDark((old) => !old))
      if (still || !document.startViewTransition || !from) return flip()
      const box = from.getBoundingClientRect()
      const x = box.left + box.width / 2
      const y = box.top + box.height / 2
      const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))
      document.documentElement.dataset.kitTheme = "changing"
      const change = document.startViewTransition(flip)
      change.ready
        .then(() =>
          document.documentElement.animate(
            { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
            { duration: 420, easing: "ease-in-out", pseudoElement: "::view-transition-new(root)" },
          ),
        )
        .catch(() => {})
      change.finished.finally(() => delete document.documentElement.dataset.kitTheme)
    },
    [still],
  )
  const answer = useCallback((id: string, status: string | null) => {
    setSlack((old) => {
      const next = { ...old }
      if (status) next[id] = status
      else delete next[id]
      return next
    })
  }, [])

  const run = model.runs[Math.min(view.run, model.runs.length - 1)]
  const value = useMemo<Board>(
    () => ({
      model,
      view,
      set,
      run,
      month: run.month,
      flag: model.runs.flatMap((item) => item.flags.map((flag) => ({ flag, item }))).findLast(
        ({ flag, item }) => flag.id === view.flag && item.date <= run.date)?.flag ?? null,
      dark,
      toggleDark,
      send,
      still,
      slack,
      answer,
    }),
    [model, view, set, run, dark, toggleDark, send, still, slack, answer],
  )
  return <Context.Provider value={value}>{children}</Context.Provider>
}
