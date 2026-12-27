import type { ComponentType } from "react"
import type { Block } from "../types"
import { AbTest } from "./AbTest"
import { Code, Sources } from "./About"
import { Runs, Thread } from "./Agent"
import { Attention } from "./Attention"
import { Explore } from "./Explore"
import { Flow } from "./Flow"
import { Hero } from "./Hero"
import { Rank } from "./Rank"
import { WhatIf } from "./WhatIf"
import { Worklist } from "./Worklist"

/** Every block a page can ask for. BLOCKS in engine/bi.py lists the same names. */
export const BLOCKS: Record<string, ComponentType<{ block: Block; order: number }>> = {
  hero: Hero, rank: Rank, attention: Attention, flow: Flow, explore: Explore, whatif: WhatIf, worklist: Worklist, abtest: AbTest, runs: Runs, thread: Thread, sources: Sources, code: Code,
}
