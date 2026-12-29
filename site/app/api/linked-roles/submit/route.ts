import { NextRequest, NextResponse } from "next/server"
import { verifyState, getLinkedSession, saveApplication, pushRoleConnection, getApplication, clearReviewMarker } from "@/lib/linked-roles"

function s(v: any, max: number) { return String(v || "").trim().slice(0, max) }

export async function POST(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ error: "Not connected" }, { status: 401 })
  const body = await request.json().catch(() => ({} as any))
  const answers = {
    preferredName: s(body.preferredName, 200),
    pronouns: s(body.pronouns, 100),
    redditUsername: s(body.redditUsername, 100),
    pronounsPage: s(body.pronounsPage, 300),
    about: s(body.about, 1024),
    age: s(body.age, 20),
    birthday: s(body.birthday, 20),
    favouriteQuote: s(body.favouriteQuote, 500),
    fursonaName: s(body.fursonaName, 200),
    fursonaSpecies: s(body.fursonaSpecies, 200),
    aboutFursona: s(body.aboutFursona, 1024),
    joinGoals: s(body.joinGoals, 1024),
    discoverySource: s(body.discoverySource, 300),
  }

  // Required fields (same as old DM flow)
  const required: Array<[keyof typeof answers, string]> = [
    ["preferredName", "Preferred name"],
    ["pronouns", "Pronouns"],
    ["about", "About you"],
    ["age", "Age"],
    ["fursonaName", "Fursona name"],
    ["fursonaSpecies", "Fursona species"],
    ["aboutFursona", "About your fursona"],
    ["joinGoals", "What are you hoping to get out of joining?"],
  ]
  for (const [k, label] of required) {
    if (!answers[k]) return NextResponse.json({ error: `${label} is required` }, { status: 400 })
  }
  if (!/^\d{1,3}$/.test(answers.age)) return NextResponse.json({ error: "Age must be a number" }, { status: 400 })
  if (answers.redditUsername && !answers.redditUsername.includes("u/")) return NextResponse.json({ error: "Reddit username must include u/" }, { status: 400 })
  if (answers.pronounsPage && !answers.pronounsPage.includes("https://")) return NextResponse.json({ error: "Pronouns page must be a https:// link" }, { status: 400 })
  if (answers.birthday && !/^\d{2}\/\d{2}\/\d{4}$/.test(answers.birthday)) return NextResponse.json({ error: "Birthday must be DD/MM/YYYY" }, { status: 400 })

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
