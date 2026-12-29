import { NextResponse } from "next/server"
import { getOAuthUrl, signState } from "@/lib/linked-roles"

export async function GET(request: Request) {
  const origin = new URL(request.url).origin
  const state = signState({ from: "linked-roles" })
  const url = getOAuthUrl(origin, state)
  return NextResponse.redirect(url)
}
