import { NextResponse } from "next/server"
import { getOAuthUrl, signState } from "@/lib/linked-roles"

export async function GET(request: Request) {
  const origin = new URL(request.url).origin
  const wanted = new URL(request.url).searchParams.get("next") || ""
  // only our own form pages, so this can't be used to send people elsewhere
  const next = /^\/(verify|ban-appeal|moderator-application|forms\/[a-z0-9-]+)$/.test(wanted) ? wanted : "/verify"
  const state = signState({ from: "linked-roles", next })
  const url = getOAuthUrl(origin, state)
  const res = NextResponse.redirect(url)
  res.cookies.set("den_lr_state", state, { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 600 })
  return res
}
