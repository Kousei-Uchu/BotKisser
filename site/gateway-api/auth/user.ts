import { json, readSession } from "../_lib"

export function GET(request: Request): Response {
  const user = readSession(request)
  if (!user) return json({ error: "Not authenticated" }, 401)
  return json(user)
}
