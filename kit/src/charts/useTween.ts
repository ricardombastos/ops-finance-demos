import { useEffect, useRef, useState } from "react"
import { animate } from "motion/react"
import { GLIDE } from "../ui"

/** Moves a list of numbers to their next values. Only for shapes: a figure halfway between two months would be a wrong figure. */
export function useTween(goal: number[], still: boolean): number[] {
  const [shown, setShown] = useState(goal)
  const last = useRef(goal)
  const key = goal.join()
  useEffect(() => {
    const from = last.current
    const put = (next: number[]) => {
      last.current = next
      setShown(next)
    }
    if (still || from.length !== goal.length) return put(goal)
    const run = animate(0, 1, { ...GLIDE, onUpdate: (share) => put(share === 1 ? goal : goal.map((to, index) => from[index] + (to - from[index]) * share)) })
    return () => run.stop()
  }, [key, still]) // `key` stands for `goal`, which is a new list on every draw
  return shown.length === goal.length ? shown : goal
}
