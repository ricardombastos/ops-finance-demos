import { useCallback, useRef, useState } from "react"

/** Charts are drawn at their real width, so text and strokes never stretch. Follows the element if it is replaced. */
export function useWidth<T extends HTMLElement>(fallback = 640) {
  const [width, setWidth] = useState(fallback)
  const watch = useRef<ResizeObserver | null>(null)
  const ref = useCallback((element: T | null) => {
    watch.current?.disconnect()
    if (!element) return
    const read = () => setWidth(Math.max(element.clientWidth, 120))
    read()
    watch.current = new ResizeObserver(read)
    watch.current.observe(element)
  }, [])
  return [ref, width] as const
}
