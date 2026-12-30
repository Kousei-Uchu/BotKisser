import { NextResponse } from "next/server"
import { getOAuthUrl, signState } from "@/lib/linked-roles"

export async function GET(request: Request) {
  const origin = new URL(request.url).origin
  const state = signState({ from: "linked-roles" })
  const url = getOAuthUrl(origin, state)
  const res = NextResponse.redirect(url)
  res.cookies.set("den_lr_state", state, { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 600 })
  return res
}
