import { saveProgress } from "@/lib/arcade/debrief"

export async function POST(req: Request) {
  return saveProgress(await req.json().catch(() => ({})))
}
