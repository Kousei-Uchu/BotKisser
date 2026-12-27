import { TimezoneLookup } from "@/components/timezone-lookup"
import { Navigation } from "@/components/navigation"

export default function TimePage() {
  return (
    <main className="min-h-screen">
      <Navigation />
      <TimezoneLookup />
    </main>
  )
}
