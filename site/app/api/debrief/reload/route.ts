import { load } from "@/lib/arcade/redis"
import { fail, touchSession } from "@/lib/arcade/session"

export async function POST(req: Request) {
  const body = await req.json().catch(() => ({}))
  if (!(await touchSession(String(body.session)))) return fail(401, "Reopen the Activity")
  // an expired refresh must not reload anyone, so only a soft check reads the token
  const token = body.soft ? await load<string>("debrief_reload", "") : ""
  return Response.json({ reload: token || String(body.seen || "") })
}
