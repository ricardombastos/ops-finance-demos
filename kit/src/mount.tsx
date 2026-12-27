import { createRoot, type Root } from "react-dom/client"
import { App } from "./App"
import "./kit.css"
import type { Model } from "./types"

/** What Streamlit passes to a component. */
export interface Host {
  data: Model
  parentElement: HTMLElement | ShadowRoot
  setStateValue: (name: string, value: unknown) => void
  setTriggerValue: (name: string, value: unknown) => void
}
const roots = new WeakMap<Element, { root: Root; uses: number }>()
const TRIGGERS = new Set(["run"])

/** Called on every rerun. The same root is kept, so filters and open panels survive a new model. */
export function render({ data, parentElement, setStateValue, setTriggerValue }: Host): () => void {
  const host = parentElement.querySelector(".kit-root")
  if (!host) return () => {}
  const kept = roots.get(host) ?? { root: createRoot(host), uses: 0 }
  roots.set(host, kept)
  const use = ++kept.uses
  kept.root.render(<App model={data} send={(name, value) => (TRIGGERS.has(name) ? setTriggerValue : setStateValue)(name, value)} />)
  return () => {
    setTimeout(() => {
      if (kept.uses !== use) return // drawn again since
      kept.root.unmount()
      roots.delete(host)
    })
  }
}
