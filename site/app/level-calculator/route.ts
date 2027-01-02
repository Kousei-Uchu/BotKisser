export function GET(request: Request) {
  return Response.redirect(new URL("/wiki/level-calculator", request.url), 308)
}
