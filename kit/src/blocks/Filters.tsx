import { useEffect, useState } from "react"
import { motion } from "motion/react"
import { monthName } from "../format"
import { useBoard } from "../state"
import { Button, Choice, SPRING } from "../ui"

/** One bar that filters everything on the page: who, how it is counted, and which month's run. */
export function Filters() {
  const { model, view, set, run, still } = useBoard()
  const [playing, setPlaying] = useState(false)
  const last = model.runs.length - 1
  useEffect(() => {
    if (!playing) return
    if (view.run >= last) return setPlaying(false)
    const timer = setTimeout(() => set({ run: view.run + 1 }), 950)
    return () => clearTimeout(timer)
  }, [playing, view.run, last, set])
  const play = () => {
    if (playing) return setPlaying(false)
    if (view.run >= last) set({ run: 0 })
    setPlaying(true)
  }
  return (
    <div className="k-filters">
      <Choice label={model.entity_label} value={view.entity ?? "All"} onChange={(id) => set({ entity: id === "All" ? null : id })}
        options={["All", ...model.entities].map((name) => ({ id: name, label: name }))} />
      {model.readings.length > 1 && <Choice label="How it is counted" value={view.reading} onChange={(reading) => set({ reading })} options={model.readings} />}
      <div className="k-time" role="group" aria-label="Month">
        <Button kind="icon" icon={playing ? "pause" : "play"} title={playing ? "Pause" : "Play the months"} onClick={play} />
        <div>
          {model.runs.map((item, index) => (
            <button key={item.date} type="button" aria-pressed={index === view.run} onClick={() => { setPlaying(false); set({ run: index }) }}
              title={item.new.length ? `New: ${item.new.join(", ")}` : "Nothing new"}>
              {item === run && <motion.span layoutId="k-month" className="k-choice-on" transition={still ? { duration: 0 } : SPRING} />}
              <span>{monthName(item.month)}</span>
              <i className={item.new.length ? "on" : ""} />
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
