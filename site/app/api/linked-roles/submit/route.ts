import { NextRequest, NextResponse } from "next/server"
import { verifyState, getLinkedSession, saveApplication, pushRoleConnection, getApplication, clearReviewMarker } from "@/lib/linked-roles"

function s(v: any, max: number) { return String(v ?? "").trim().slice(0, max) }

export async function POST(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ error: "Not connected" }, { status: 401 })
  const body = await request.json().catch(() => ({} as any))
  const raw = (body && typeof body === "object") ? body : {}

  // known fields (default form) + keep any extra dynamic fields
  const answers: Record<string, string> = {}
  for (const [k, v] of Object.entries(raw)) {
    if (typeof v === "string" || typeof v === "number" || typeof v === "boolean") {
      answers[k] = s(v, 2000)
    }
  }

  // Basic validation for default den-application fields when present/expected
  const required = ["preferredName","pronouns","about","age","fursonaName","fursonaSpecies","aboutFursona","joinGoals"]
  for (const k of required) {
    if (k in answers && !answers[k]) return NextResponse.json({ error: `${k} is required` }, { status: 400 })
    // if the form sent this field set at all, enforce; if using a custom form it may omit
  }
  // If it's the default-style submission (has preferredName key), enforce requireds
  const looksLikeDefault = "preferredName" in answers || "aboutFursona" in answers
  if (looksLikeDefault) {
    for (const k of required) {
      if (!answers[k]) return NextResponse.json({ error: `Missing required field: ${k}` }, { status: 400 })
    }
    if (answers.age && !/^\d{1,3}$/.test(answers.age)) return NextResponse.json({ error: "Age must be a number" }, { status: 400 })
    if (answers.redditUsername && !answers.redditUsername.includes("u/")) return NextResponse.json({ error: "Reddit username must include u/" }, { status: 400 })
    if (answers.pronounsPage && !answers.pronounsPage.includes("https://")) return NextResponse.json({ error: "Pronouns page must be a https:// link" }, { status: 400 })
    if (answers.birthday && !/^\d{2}\/\d{2}\/\d{4}$/.test(answers.birthday)) return NextResponse.json({ error: "Birthday must be DD/MM/YYYY" }, { status: 400 })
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
    platform_username: answers.preferredName || session.username,
    metadata: {
      verified: 1,
      is_member: 0,
      application_submitted: 1,
    },
  }).catch(() => null)
  return NextResponse.json({ ok: true })
}
