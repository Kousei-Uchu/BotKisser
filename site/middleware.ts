import { NextRequest, NextResponse } from "next/server"

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl
  const isProtected = pathname.startsWith("/wiki") || pathname.startsWith("/api/wiki") || pathname.startsWith("/wiki-archive")
  if (!isProtected) return NextResponse.next()
  const token = request.cookies.get("den_wiki_session")?.value
  if (token) return NextResponse.next()
  const loginUrl = new URL("/wiki-login", request.url)
  loginUrl.searchParams.set("next", pathname)
  return NextResponse.redirect(loginUrl)
}

export const config = {
  matcher: ["/wiki/:path*", "/api/wiki/:path*", "/wiki-archive/:path*"],
}
