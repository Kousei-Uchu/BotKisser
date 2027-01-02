// Upstash Redis over HTTPS. Same keys and JSON shapes as utils/arcade/store.py, which the bot still uses.
import crypto from "crypto"
import { parse, stringify } from "./json"

export async function cmd(...args: (string | number)[]): Promise<any> {
  const url = process.env.UPSTASH_REDIS_REST_URL?.trim(), token = process.env.UPSTASH_REDIS_REST_TOKEN?.trim()
  if (!url || !token) throw new Error("Upstash is not configured")
  const res = await fetch(url, {
    method: "POST", cache: "no-store", signal: AbortSignal.timeout(8000),
    headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(args.map(String)),
  })
  if (!res.ok) throw new Error(`Redis ${res.status}`)
  return (await res.json()).result
}

export async function load<T = any>(name: string, empty: T): Promise<T> {
  const raw = await cmd("GET", `arc:${name}`)
  return raw ? parse(raw) : empty
}
export const save = (name: string, value: unknown) => cmd("SET", `arc:${name}`, stringify(value))

export async function withLock<T>(name: string, run: () => Promise<T>): Promise<T> {
  const key = `lock:${name}`, token = crypto.randomBytes(8).toString("hex")
  const until = Date.now() + 20_000
  while (!(await cmd("SET", key, token, "NX", "EX", 90))) {
    if (Date.now() > until) throw new Error(`Busy: ${name}`)
    await new Promise((r) => setTimeout(r, 300))
  }
  try { return await run() } finally {
    if ((await cmd("GET", key)) === token) await cmd("DEL", key)
  }
}
