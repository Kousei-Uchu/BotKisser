import { NextRequest, NextResponse } from "next/server"
import { verifyState, getLinkedSession, saveApplication, pushRoleConnection, getApplication, clearReviewMarker } from "@/lib/linked-roles"

function s(v: any, max: number) { return String(v ?? "").trim().slice(0, max) }

export async function POST(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ error: "Not connected" }, { status: 401 })
  const body = await request.json().catch(() => ({} as any))
  const raw = (body && typeof body === "object") ? body : {}
  const formId = String((raw as any).__formId || "den-application")

  // known fields (default form) + keep any extra dynamic fields
  const answers: Record<string, string> = {}
  for (const [k, v] of Object.entries(raw)) {
    if (k === "__formId") continue
    if (typeof v === "string" || typeof v === "number" || typeof v === "boolean") {
      answers[k] = s(v, 2000)
    }
  }

  // Ban appeal / generic form submission
  if (formId !== "den-application") {
    const session = await getLinkedSession(String(state.uid))
    if (!session) return NextResponse.json({ error: "Session expired, reconnect Discord" }, { status: 401 })
    const required = Object.entries(answers).length > 0 // minimal; real validation comes from form
    if (!required) return NextResponse.json({ error: "Empty submission" }, { status: 400 })
    // store separately
    const { UPSTASH_REDIS_REST_URL, UPSTASH_REDIS_REST_TOKEN, KV_REST_API_URL, KV_REST_API_TOKEN } = process.env as any
    const url = UPSTASH_REDIS_REST_URL || KV_REST_API_URL
    const token = UPSTASH_REDIS_REST_TOKEN || KV_REST_API_TOKEN
    if (url && token) {
      const payload = JSON.stringify({ discordId: session.discordId, username: session.username, formId, answers, submittedAt: new Date().toISOString(), status: "submitted" })
      await fetch(url, { method:"POST", headers:{ Authorization:`Bearer ${token}`, "Content-Type":"application/json" }, body: JSON.stringify(["SET", `lr:form:${formId}:${session.discordId}`, payload]) })
      await fetch(url, { method:"POST", headers:{ Authorization:`Bearer ${token}`, "Content-Type":"application/json" }, body: JSON.stringify(["LPUSH", `lr:forms:${formId}`, session.discordId]) })
      await fetch(url, { method:"POST", headers:{ Authorization:`Bearer ${token}`, "Content-Type":"application/json" }, body: JSON.stringify(["LTRIM", `lr:forms:${formId}`, 0, 499]) })
    }
    return NextResponse.json({ ok: true })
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

  // Birthday/age consistency check (default form)
  if (looksLikeDefault && answers.birthday && answers.age) {
    const m = answers.birthday.match(/^(\d{2})\/(\d{2})\/(\d{4})$/)
    const ageNum = parseInt(answers.age, 10)
    if (m && !Number.isNaN(ageNum)) {
      const dd = parseInt(m[1],10), mm = parseInt(m[2],10)-1, yy = parseInt(m[3],10)
      const dob = new Date(Date.UTC(yy, mm, dd))
      if (!Number.isNaN(dob.getTime())) {
        const now = new Date()
        let calc = now.getUTCFullYear() - dob.getUTCFullYear()
        const before = (now.getUTCMonth() < dob.getUTCMonth()) || (now.getUTCMonth() === dob.getUTCMonth() && now.getUTCDate() < dob.getUTCDate())
        if (before) calc -= 1
        if (calc !== ageNum) {
          return NextResponse.json({ error: `Birthday and age don't match (birthday implies age ${calc}). Please check both.` }, { status: 400 })
        }
      }
    }
  }

  if (existing?.status === "accepted") {
    // Edit existing intro: no staff notification, keep accepted status.
    const app = {
      ...existing,
      discordId: session.discordId,
      username: session.username,
      answers,
      editedAt: new Date().toISOString(),
      status: "accepted" as const,
      introNeedsUpdate: true,
    }
    await saveApplication(app)
    await pushRoleConnection(session.accessToken, {
      platform_name: "The Den",
      platform_username: answers.preferredName || session.username,
      metadata: {
        verified: 1,
        is_member: 1,
        application_submitted: 1,
      },
    }).catch(() => null)
    return NextResponse.json({ ok: true, edited: true })
  }

  const wasPending = existing?.status === "submitted"
  const app = {
    ...(existing || {}),
    discordId: session.discordId,
    username: session.username,
    answers,
    submittedAt: existing?.submittedAt || new Date().toISOString(),
    editedAt: existing ? new Date().toISOString() : undefined,
    status: "submitted" as const,
  }
  await saveApplication(app)
  // Don't notify staff again for edits to a pending application.
  if (!wasPending) {
    await clearReviewMarker(session.discordId)
  }
  await pushRoleConnection(session.accessToken, {
    platform_name: "The Den",
    platform_username: answers.preferredName || session.username,
    metadata: {
      verified: 1,
      is_member: 0,
      application_submitted: 1,
    },
  }).catch(() => null)
  return NextResponse.json({ ok: true, edited: wasPending })
}
