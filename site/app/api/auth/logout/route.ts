import { NextResponse } from "next/server"
import { sessionCookieName } from "@/lib/wiki-auth"

export async function POST(request: Request) {
  const origin = new URL(request.url).origin
  const res = NextResponse.redirect(`${origin}/wiki`)
  res.cookies.set(sessionCookieName(), "", { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 0 })
  return res
}

export async function GET(request: Request) {
  return POST(request)
}
