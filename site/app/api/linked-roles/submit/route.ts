import { NextRequest, NextResponse } from "next/server"
import { checkAnswers } from "@/lib/form-answers"
import { verifyState, getLinkedSession, saveApplication, readApplication, clearReviewMarker, saveFormEntry, getOpenForm } from "@/lib/linked-roles"

function s(v: any, max: number) { return String(v ?? "").trim().slice(0, max) }

async function isGuildAdmin(discordId: string): Promise<boolean> {
  const token = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN
  const guildId = process.env.DISCORD_GUILD_ID || "1071601574616498248"
  if (!token) return false
  try {
    const res = await fetch(`https://discord.com/api/v10/guilds/${guildId}/members/${discordId}`, {
      headers: { Authorization: `Bot ${token}` },
      cache: "no-store",
    })
    if (!res.ok) return false
    const member = await res.json() as any
    // Admin+ for now: check permissions via roles is complex; use a simple role/id allowlist env or Administrator bit.
    // Fallback: allow configured admin IDs.
    const adminIds = (process.env.WIKI_ADMIN_IDS || process.env.ADMIN_USER_IDS || process.env.OWNER_ID || "").split(",").map(s=>s.trim()).filter(Boolean)
    if (adminIds.includes(discordId)) return true
    // Also check for Administrator permission on member roles by fetching guild roles (best effort)
    const rolesRes = await fetch(`https://discord.com/api/v10/guilds/${guildId}/roles`, { headers: { Authorization: `Bot ${token}` }, cache: "no-store" })
    if (!rolesRes.ok) return false
    const roles = await rolesRes.json() as any[]
    const roleMap = new Map(roles.map((r:any)=>[String(r.id), r]))
    for (const rid of (member.roles || [])) {
      const role = roleMap.get(String(rid))
      if (!role) continue
      const perms = BigInt(role.permissions || "0")
      const ADMIN = BigInt(0x8)
      if ((perms & ADMIN) === ADMIN) return true
    }
    // guild owner check
    const gRes = await fetch(`https://discord.com/api/v10/guilds/${guildId}?with_counts=false`, { headers: { Authorization: `Bot ${token}` }, cache: "no-store" })
    if (gRes.ok) {
      const g = await gRes.json() as any
      if (String(g.owner_id) === String(discordId)) return true
    }
  } catch {}
  return false
}

export async function POST(request: NextRequest) {
  try {
    return await submit(request)
  } catch {
    return NextResponse.json({ error: "Couldn't save your submission. Please try again." }, { status: 502 })
  }
}

async function submit(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ error: "Not connected" }, { status: 401 })
  const body = await request.json().catch(() => ({} as any))
  const raw = (body && typeof body === "object") ? body : {}
  const formId = String((raw as any).__formId || "den-application")
  const assistedTargetId = String((raw as any).__assistedTargetId || "").trim()

  const form = await getOpenForm(formId)
  if (!form) {
    return NextResponse.json({ error: "That form isn't accepting submissions" }, { status: 400 })
  }
  const { answers, error } = checkAnswers(form, raw as Record<string, unknown>)
  if (error) return NextResponse.json({ error }, { status: 400 })

  // Ban appeal / moderator application
  if (formId !== "den-application") {
    let targetDiscordId = String(state.uid)
    let targetUsername = String(state.u || "")
    if (assistedTargetId) {
      const ok = await isGuildAdmin(String(state.uid))
      if (!ok) return NextResponse.json({ error: "Assisted mode requires Admin+" }, { status: 403 })
      if (!/^\d{15,20}$/.test(assistedTargetId)) return NextResponse.json({ error: "Invalid target user ID" }, { status: 400 })
      targetDiscordId = assistedTargetId
      targetUsername = s((raw as any).__assistedTargetName || assistedTargetId, 100)
    } else if (!(await getLinkedSession(String(state.uid)))) {
      return NextResponse.json({ error: "Session expired, reconnect Discord" }, { status: 401 })
    }
    if (!Object.values(answers).some(Boolean)) return NextResponse.json({ error: "Empty submission" }, { status: 400 })
    try {
      await saveFormEntry(formId, targetDiscordId, { discordId: targetDiscordId, username: targetUsername, formId, answers, submittedAt: new Date().toISOString(), status: "submitted", submittedBy: assistedTargetId ? String(state.uid) : undefined })
    } catch {
      return NextResponse.json({ error: "Couldn't save your submission. Please try again." }, { status: 502 })
    }
    return NextResponse.json({ ok: true })
  }

  let targetDiscordId = String(state.uid)
  let targetUsername = String(state.u || "")
  if (assistedTargetId) {
    const ok = await isGuildAdmin(String(state.uid))
    if (!ok) return NextResponse.json({ error: "Assisted mode requires Admin+" }, { status: 403 })
    if (!/^\d{15,20}$/.test(assistedTargetId)) return NextResponse.json({ error: "Invalid target user ID" }, { status: 400 })
    targetDiscordId = assistedTargetId
    targetUsername = s((raw as any).__assistedTargetName || assistedTargetId, 100)
  } else if (!(await getLinkedSession(String(state.uid)))) {
    return NextResponse.json({ error: "Session expired, reconnect Discord" }, { status: 401 })
  }
  const existing = await readApplication(targetDiscordId)

  // Birthday/age consistency check (default form)
  if (answers.birthday && answers.age) {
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

  async function syncTimezone() {
    const tz = String(answers.timezone || "").trim()
    if (!tz) return
    try { new Intl.DateTimeFormat("en", { timeZone: tz }) } catch { return }
    const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
    const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN
    if (!UPSTASH_URL || !UPSTASH_TOKEN) return
    const rec = { uuid: targetDiscordId, discordUsername: targetUsername, discordDisplayName: targetUsername, discordId: targetDiscordId, timezone: tz, updatedAt: new Date().toISOString() }
    const headers = { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" }
    await fetch(UPSTASH_URL, { method: "POST", headers, body: JSON.stringify(["SET", `site:timezone:${targetDiscordId}`, JSON.stringify(rec)]), cache: "no-store" }).catch(() => null)
    await fetch(UPSTASH_URL, { method: "POST", headers, body: JSON.stringify(["LREM", "site:timezones", 0, targetDiscordId]), cache: "no-store" }).catch(() => null)
    await fetch(UPSTASH_URL, { method: "POST", headers, body: JSON.stringify(["LPUSH", "site:timezones", targetDiscordId]), cache: "no-store" }).catch(() => null)
    await fetch(UPSTASH_URL, { method: "POST", headers, body: JSON.stringify(["LTRIM", "site:timezones", 0, 999]), cache: "no-store" }).catch(() => null)
  }

  if (existing?.status === "accepted") {
    // Edit existing intro: no staff notification, keep accepted status.
    const app = {
      ...existing,
      discordId: targetDiscordId,
      username: targetUsername,
      answers,
      editedAt: new Date().toISOString(),
      status: "accepted" as const,
      introNeedsUpdate: true,
    }
    await saveApplication(app)
    await syncTimezone().catch(() => null)

    return NextResponse.json({ ok: true, edited: true })
  }

  const wasPending = existing?.status === "submitted" || existing?.status === "interview"
  const app = {
    ...(existing || {}),
    discordId: targetDiscordId,
    username: targetUsername,
    answers,
    submittedAt: wasPending && existing?.submittedAt ? existing.submittedAt : new Date().toISOString(),
    editedAt: wasPending ? new Date().toISOString() : undefined,
    status: existing?.status === "interview" ? ("interview" as const) : ("submitted" as const),
  }
  await saveApplication(app)
  await syncTimezone().catch(() => null)
  // Don't notify staff again for edits to a pending application.
  if (!wasPending) {
    await clearReviewMarker(targetDiscordId)
  }

  return NextResponse.json({ ok: true, edited: wasPending })
}
