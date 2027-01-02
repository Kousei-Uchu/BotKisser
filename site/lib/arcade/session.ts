// Game sessions, shared with the Python endpoints that are still to be moved.
import crypto from "crypto"
import { cmd } from "./redis"

const TTL = 86400
export const GAMES = ["anchor", "deepdive", "echo", "fathom", "ladder", "shoals", "words"]
export const homeGuild = () => process.env.ARCADE_SERVER_ID || "1071601574616498248"

// Discord IDs don't fit in a JavaScript number, and Python expects numbers here, so write their digits directly.
export async function createSession(s: { uid: string; guild: string; channel: string; slug: string; mode: string }) {
  if (!/^\d+$/.test(s.guild) || !/^\d+$/.test(s.channel)) throw new Error("Bad guild or channel")
  const key = crypto.randomBytes(24).toString("base64url")
  const json = `{"uid":${JSON.stringify(s.uid)},"guild":${s.guild},"channel":${s.channel},"slug":${JSON.stringify(s.slug)},"mode":${JSON.stringify(s.mode)}}`
  await cmd("SET", `sess:${key}`, json, "EX", TTL)
  return key
}

export async function touchSession(key: string) {
  return (await cmd("EXPIRE", `sess:${key}`, TTL)) === 1
}

export const fail = (status: number, message: string) => new Response(message, { status })
