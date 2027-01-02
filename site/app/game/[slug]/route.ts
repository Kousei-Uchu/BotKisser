import { gamePage } from "@/lib/arcade/pages"
import { fail, GAMES } from "@/lib/arcade/session"

export async function GET(_req: Request, { params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  return GAMES.includes(slug) ? gamePage(slug) : fail(404, "Not found")
}
