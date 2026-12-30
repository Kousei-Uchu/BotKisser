import { NextRequest, NextResponse } from "next/server"
import { verifyState, getLinkedSession } from "@/lib/linked-roles"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

async function upstash(cmd: any[]) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return null
  const res = await fetch(UPSTASH_URL, {
    method: "POST",
    headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(cmd),
    cache: "no-store",
  })
  if (!res.ok) return null
  const data = await res.json() as any
  return data.result ?? null
}

export async function GET(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ ok: false })
  const session = await getLinkedSession(String(state.uid))
  // Prefer exact Discord ID match
  const byId = await upstash(["GET", "intro:prefill:id:" + String(state.uid)])
  if (byId) {
    try {
      const parsed = JSON.parse(byId)
      if (parsed?.answers && typeof parsed.answers === "object") {
        return NextResponse.json({ ok: true, answers: parsed.answers, source: "intro-sheet-id" })
      }
    } catch {}
  }
  // Fall back to the username only. Display names aren't unique, so matching one would hand out someone else's answers.
  const username = String((session as any)?.discordUsername || "").toLowerCase()
  if (username) {
    const raw = await upstash(["GET", "intro:prefill:" + username])
    if (raw) {
      try {
        const parsed = JSON.parse(raw)
        const owner = String(parsed?.user_id || "")
        if (parsed?.answers && typeof parsed.answers === "object" && (!owner || owner === String(state.uid))) {
          return NextResponse.json({ ok: true, answers: parsed.answers, source: "intro-sheet" })
        }
      } catch {}
    }
  }
  return NextResponse.json({ ok: false })
}
