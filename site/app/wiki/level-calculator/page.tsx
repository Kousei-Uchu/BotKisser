import { LevelCalculator } from "./level-calculator"
import { Gate } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"

export const metadata = { title: "Level XP Calculator - The Den Wiki" }

export default async function LevelCalculatorWikiPage() {
  if ((await getViewer()).level === "public") return <Gate title="Level XP Calculator" need="member" next="/wiki/level-calculator" />
  return (
    <article>
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[1.4px] text-muted-foreground uppercase">Botkisser · Features</p>
          <h1 className="mt-2 text-2xl font-bold tracking-[-0.5px]">Level XP Calculator</h1>
          <p className="mt-2 text-sm text-muted-foreground">Figure out how much XP and how many messages you need to reach a level.</p>
        </div>
        <span className="rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">member only</span>
      </div>
      <LevelCalculator />
    </article>
  )
}
