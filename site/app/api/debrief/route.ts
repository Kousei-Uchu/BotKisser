import { gate } from "@/lib/arcade/debrief"

export async function POST(req: Request) {
  return gate(await req.json().catch(() => ({})))
}
