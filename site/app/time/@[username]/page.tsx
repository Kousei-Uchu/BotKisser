import { TimezoneLookup } from "@/components/timezone-lookup"
import { Navigation } from "@/components/navigation"

// This page handles the /time/@username route pattern
export default function UserTimePage() {
  return (
    <main className="min-h-screen">
      <Navigation />
      <TimezoneLookup />
    </main>
  )
}
