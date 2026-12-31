export const metadata = { title: "Level XP Calculator — The Den Wiki" }

export default function LevelCalculatorWikiPage() {
  return (
    <article>
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[1.4px] text-muted-foreground uppercase">Botkisser Features</p>
          <h1 className="mt-2 text-2xl font-bold tracking-[-0.5px]">Level XP Calculator</h1>
          <p className="mt-2 text-sm text-muted-foreground">Figure out how much XP and how many messages you need to reach a level.</p>
        </div>
        <span className="rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">public</span>
      </div>
      <div className="rounded-xl border border-border overflow-hidden bg-card">
        <iframe
          src="/level-calculator"
          title="Level XP Calculator"
          className="w-full"
          style={{ height: "900px", border: 0 }}
          loading="lazy"
        />
      </div>
      <p className="mt-3 text-xs text-muted-foreground">
        Open the calculator directly at <a className="text-primary hover:underline" href="/level-calculator">/level-calculator</a>.
      </p>
    </article>
  )
}
