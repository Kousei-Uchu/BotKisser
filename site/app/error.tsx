"use client"

import Link from "next/link"

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="min-h-screen bg-background">
      <div className="max-w-3xl mx-auto px-4 py-24 text-center">
        <h1 className="text-4xl font-bold">Something went wrong</h1>
        <p className="mt-3 text-muted-foreground">The page couldn’t load. It’s usually temporary.</p>
        <div className="mt-8 flex justify-center gap-4">
          <button onClick={reset} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground">Try again</button>
          <Link href="/" className="rounded-lg border border-border px-4 py-2 text-sm font-semibold">Go home</Link>
        </div>
      </div>
    </main>
  )
}
