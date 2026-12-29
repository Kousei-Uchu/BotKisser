import { NextRequest, NextResponse } from "next/server"
import { verifyState, getLinkedSession, saveApplication, pushRoleConnection, getApplication, clearReviewMarker } from "@/lib/linked-roles"

export async function POST(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ error: "Not connected" }, { status: 401 })
  const body = await request.json().catch(() => ({} as any))
  const answers = {
    preferredName: String(body.preferredName || "").slice(0, 200),
    pronouns: String(body.pronouns || "").slice(0, 100),
    age: String(body.age || "").slice(0, 20),
    about: String(body.about || "").slice(0, 1000),
    goals: String(body.goals || "").slice(0, 1000),
    source: String(body.source || "").slice(0, 200),
  }
  if (!answers.preferredName || !answers.pronouns || !answers.age || !answers.about || !answers.goals) {
    return NextResponse.json({ error: "Missing required fields" }, { status: 400 })
  }
  const session = await getLinkedSession(String(state.uid))
  if (!session) return NextResponse.json({ error: "Session expired, reconnect Discord" }, { status: 401 })
  const existing = await getApplication(session.discordId)
  if (existing?.status === "accepted") {
    return NextResponse.json({ error: "Already accepted" }, { status: 400 })
  }
  const app = {
    discordId: session.discordId,
    username: session.username,
    answers,
    submittedAt: new Date().toISOString(),
    status: "submitted" as const,
  }
  await saveApplication(app)
  await clearReviewMarker(session.discordId)
  await pushRoleConnection(session.accessToken, {
    platform_name: "The Den",
    platform_username: app.answers.preferredName || session.username,
    metadata: {
      verified: 1,
      is_member: 0,
      application_submitted: 1,
    },
  }).catch(() => null)
  return NextResponse.json({ ok: true })
}
