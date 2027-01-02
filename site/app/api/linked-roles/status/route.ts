import { NextRequest, NextResponse } from "next/server"
import { verifyState, getApplication, getLinkedSession, getFormStatus } from "@/lib/linked-roles"

export async function GET(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ connected: false })
  const [app, session] = await Promise.all([getApplication(String(state.uid)), getLinkedSession(String(state.uid))])
  const formId = request.nextUrl.searchParams.get("form") || ""
  const entry = session && /^[\w-]{1,60}$/.test(formId) ? await getFormStatus(formId, String(state.uid)) : null
  return NextResponse.json({ connected: !!session, user: { id: state.uid, username: state.u }, application: app, entry })
}
