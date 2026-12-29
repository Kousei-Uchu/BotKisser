import { NextRequest, NextResponse } from "next/server"
import { verifyState, getApplication, getLinkedSession } from "@/lib/linked-roles"

export async function GET(request: NextRequest) {
  const cookie = request.cookies.get("den_lr_session")?.value || ""
  const state = verifyState(cookie)
  if (!state?.uid) return NextResponse.json({ connected: false })
  const [app, session] = await Promise.all([getApplication(String(state.uid)), getLinkedSession(String(state.uid))])
  return NextResponse.json({ connected: !!session, user: { id: state.uid, username: state.u }, application: app })
}
