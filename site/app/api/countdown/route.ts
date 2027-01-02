import { countdown } from "@/lib/arcade/debrief"

export async function POST(req: Request) {
  return countdown(await req.json().catch(() => ({})))
}
